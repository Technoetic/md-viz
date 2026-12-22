# diskv

Diskv (disk-vee) is a simple, persistent key-value store for Go programs. Each
value is one plain file on disk, named after its key, and values you have read
can be served from memory.

<!-- md-viz:start:calls -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/calls-dark.svg">
  <img src="docs/calls.svg" width="640" alt="What four diskv calls do in memory and on disk. Write stores the value 123 in the file my-data-dir/alpha. The first Read takes it from the disk and leaves a copy in memory. The next Read takes it from memory. Erase removes the copy and the file">
</picture>
<!-- md-viz:end:calls -->

Your data is always flatly available on the disk. diskv will never do anything
that would prevent you from accessing, copying, backing up, or otherwise
interacting with it via common UNIX command-line tools.

[Installing](#installing) · [Usage](#usage) · [What else there is](#what-else-there-is) · [Where files go](#basic-idea) · [Examples](#examples) · [API reference](https://pkg.go.dev/github.com/peterbourgon/diskv/v3)

## Installing

1. Install [Go](https://go.dev/doc/install) 1.12 or later, with a prepackaged binary or [from source](https://go.dev/doc/install/source).
2. In the folder of your Go module (`go mod init example` starts a new one), run

   ```sh
   go get github.com/peterbourgon/diskv/v3
   ```

3. Save the program below as `main.go`.
4. Run `go run .` and it prints `[49 50 51]`, the three bytes of `123`.

## Usage

```go
package main

import (
	"fmt"
	"github.com/peterbourgon/diskv/v3"
)

func main() {
	// Simplest transform function: put all the data files into the base dir.
	flatTransform := func(s string) []string { return []string{} }

	// Initialize a new diskv store, rooted at "my-data-dir", with a 1MB cache.
	d := diskv.New(diskv.Options{
		BasePath:     "my-data-dir",
		Transform:    flatTransform,
		CacheSizeMax: 1024 * 1024,
	})

	// Write three bytes to the key "alpha".
	key := "alpha"
	d.Write(key, []byte{'1', '2', '3'})

	// Read the value back out of the store.
	value, _ := d.Read(key)
	fmt.Printf("%v\n", value)

	// Erase the key+value from the store (and the disk).
	d.Erase(key)
}
```

Leave out the last call, and `cat my-data-dir/alpha` shows `123`.

> [!CAUTION]
> `d.EraseAll()` deletes the whole `BasePath` folder, including files that diskv
> did not write. Give diskv a folder of its own.

## What else there is

| You want | You use |
|---|---|
| [Folders for the files](#basic-idea) | `Transform` |
| [Slashes in keys, other file names](#advanced-path-transformation) | `AdvancedTransform` and `InverseTransform` |
| [Repeated reads from memory](#adding-a-cache) | `CacheSizeMax` |
| [Keys in order](#adding-order) | `Index` and `IndexLess` |
| [Compressed files](#adding-compression) | `Compression` |
| [Very large values](#streaming) | `ReadStream` and `WriteStream` |

Every option belongs in `diskv.Options` and may be left out.

## Theory

### Basic idea

At its core, diskv is a map of a key (`string`) to arbitrary data (`[]byte`).
A function that you provide decides in which folder the file of a key is stored:

<!-- md-viz:start:paths -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/paths-dark.svg">
  <img src="docs/paths.svg" width="640" alt="Three transform functions and the file each one chooses for a key. SimpleTransform stores the key abcabc as my-data-dir/abcabc. A function that splits after every 3 characters stores it as my-data-dir/abc/abc/abcabc. AdvancedTransformExample stores the key alpha/beta/gamma as my-data-dir/alpha/beta/gamma.txt">
</picture>
<!-- md-viz:end:paths -->

A `TransformFunc` takes a key and returns the list of folders (`[]string`). The
simplest one places all keys in the same base directory:

```go
func SimpleTransform (key string) []string {
    return []string{}
}
```

> [!IMPORTANT]
> One valid key must not become a folder on the path of another valid key. With a
> split after every 3 characters:
>
> ```go
> d.Write("abcabc", val) // OK: written to <base>/abc/abc/abcabc
> d.Write("abc", val)    // Error: attempted write to <base>/abc/abc, but it's a directory
> ```
>
> This will be addressed in an upcoming version of diskv.

The design is inspired by [Redis diskstore][6]; the
[content-addressable-store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/content-addressable-store/cas.go) example
has a TransformFunc which emulates the default diskstore behavior.

[6]: http://groups.google.com/group/redis-db/browse_thread/thread/d444bc786689bde9?pli=1

### Advanced path transformation

With `AdvancedTransform` you also control the file name, and keys may contain
slashes or special characters. Your function returns a `PathKey`: the folders and
the file name, both clean of any slashes or special characters. You must also
provide its inverse, which `Keys` uses to turn files back into keys.

```go
func AdvancedTransformExample(key string) *diskv.PathKey {
	path := strings.Split(key, "/")
	last := len(path) - 1
	return &diskv.PathKey{
		Path:     path[:last],
		FileName: path[last] + ".txt",
	}
}

func InverseTransformExample(pathKey *diskv.PathKey) (key string) {
	// Keys also calls this for folders, so a name without ".txt" is no error.
	name := strings.TrimSuffix(pathKey.FileName, ".txt")
	return strings.Join(append(pathKey.Path, name), "/")
}
```

<details>
<summary>The program that uses both: it stores <code>¡Hola!</code> in <code>my-data-dir/alpha/beta/gamma.txt</code></summary>

```go
func main() {
	d := diskv.New(diskv.Options{
		BasePath:          "my-data-dir",
		AdvancedTransform: AdvancedTransformExample,
		InverseTransform:  InverseTransformExample,
		CacheSizeMax:      1024 * 1024,
	})
	// Write some text to the key "alpha/beta/gamma".
	key := "alpha/beta/gamma"
	d.WriteString(key, "¡Hola!") // will be stored in "<basedir>/alpha/beta/gamma.txt"
	fmt.Println(d.ReadString("alpha/beta/gamma"))
}
```

</details>

### Adding a cache

`CacheSizeMax` is the size of the cache in bytes; without it nothing is cached.
A value enters the cache when it is read, not when it is written. The cache is a
simple map, combined with a RWMutex to provide safe concurrent access.

### Adding order

diskv is a key-value store and therefore inherently unordered. For ordered keys,
pass something which satisfies the `diskv.Index` interface, and your own Less
function. A default implementation, `BTreeIndex`, uses Google's
[btree](https://github.com/google/btree) package.

```go
d := diskv.New(diskv.Options{
	BasePath:  "my-data-dir",
	Index:     &diskv.BTreeIndex{},
	IndexLess: func(a, b string) bool { return a < b },
})
first := d.Index.Keys("", 10) // the first 10 keys, in order
```

### Adding compression

Pass a `diskv.Compression`, and all Writes and Reads go through it. Ready to use,
with stdlib algorithms: `diskv.NewGzipCompression()` and
`diskv.NewZlibCompression()`. Data is cached compressed; the cost of
decompression is borne with each Read.

### Streaming

`ReadStream` and `WriteStream` take and return streams instead of `[]byte`, to
allow very large data to be handled efficiently.

## Examples

| Program | What it shows |
|---|---|
| [super-simple-store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/super-simple-store/super-simple-store.go) | write, read and erase, with error checks |
| [content-addressable-store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/content-addressable-store/cas.go) | the MD5 sum of a value as its key, 2 characters per folder |
| [advanced-transform](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/advanced-transform/advanced-transform.go) | keys with slashes, files with `.txt` |
| [git-like-store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/git-like-store/git-like-store.go) | hashes in `objects/`, other keys by their slashes |

## Future plans

 * Needs plenty of robust testing: huge datasets, etc...
 * More thorough benchmarking
 * Your suggestions for use-cases I haven't thought of

## Credits and contributions

Original idea, design and implementation: [Peter Bourgon](https://github.com/peterbourgon)
Other collaborations: [Javier Peletier](https://github.com/jpeletier) ([Epic Labs](https://www.epiclabs.io))
