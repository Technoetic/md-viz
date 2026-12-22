# diskv

Diskv (disk-vee) is a simple, persistent key-value store for Go programs. Each
value is an ordinary file in a folder you choose, and an optional cache in
memory makes repeated reads fast.

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/write-read-erase-dark.svg">
  <img src="docs/write-read-erase.svg" width="640" alt="One key in diskv: Write creates a file, Read returns it and fills the cache, Erase removes both. After Write, the folder my-data-dir holds a file named alpha with the content 123 and the cache is empty. After Read, the value is also in the cache in memory. After Erase, the file and the cached copy are gone">
</picture>
<!-- md-viz:end:idea -->

**Go to:** [Installing](#installing) · [Usage](#usage) · [What you can add](#what-you-can-add) · [Theory](#theory) · [API reference](https://pkg.go.dev/github.com/peterbourgon/diskv/v3)

## Installing

Install [Go](https://go.dev/doc/install), then run this in the folder of your program:

```bash
go mod init example   # only in a new, empty folder
go get github.com/peterbourgon/diskv/v3
```

## Usage

1. Save this as `main.go`. It makes the three calls in the picture.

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
   	fmt.Printf("%v\n", value) // [49 50 51], the bytes of "123"

   	// Erase the key+value from the store (and the disk).
   	d.Erase(key)
   }
   ```

2. Run it with `go run main.go`.
3. To see the file, delete the `d.Erase(key)` line, run it again and look with
   `cat my-data-dir/alpha`.

## What you can add

These are fields of `diskv.Options` and methods of the store. The
[API reference](https://pkg.go.dev/github.com/peterbourgon/diskv/v3) has the rest,
such as atomic writes with `TempDir`.

| You want | You use |
|---|---|
| Files spread over subfolders | [`Transform`](#basic-idea) |
| Slashes in keys, your own file names | [`AdvancedTransform`, `InverseTransform`](#advanced-path-transformation) |
| Faster repeated reads | [`CacheSizeMax`](#adding-a-cache) |
| Keys in order | [`Index`, `IndexLess`](#adding-order) |
| Smaller files | [`Compression`](#adding-compression) |
| Very large values | [`WriteStream`, `ReadStream`](#streaming) |

Complete programs to run:

- [super-simple-store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/super-simple-store/super-simple-store.go): write, read, erase, with error handling
- [content-addressable-store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/content-addressable-store/cas.go): MD5 keys, two characters per folder
- [advanced-transform](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/advanced-transform/advanced-transform.go): keys with slashes, files ending in `.txt`
- [git-like-store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/git-like-store/git-like-store.go): hashes under `objects/`, other keys as paths

## Theory

### Basic idea

At its core, diskv is a map of a key (`string`) to arbitrary data (`[]byte`).
Each value is written to a single file. Your transform function takes the key
and returns the list of folders for that file:

<!-- md-viz:start:paths -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/key-to-path-dark.svg">
  <img src="docs/key-to-path.svg" width="640" alt="The transform function decides in which folder the file of a key is stored. With an empty path list the key abcabc becomes my-data-dir/abcabc. With the path list abc, abc it becomes my-data-dir/abc/abc/abcabc. With AdvancedTransform the key alpha/beta/gamma becomes my-data-dir/alpha/beta/gamma.txt">
</picture>
<!-- md-viz:end:paths -->

With `Transform`, the file has the same name as the key. The simplest function
puts all keys in the base directory:

```go
func SimpleTransform (key string) []string {
    return []string{}
}
```

> [!WARNING]
> Make sure that no valid key resolves to a directory of another key. If your
> function splits on every 3 characters, then
>
> ```go
> d.Write("abcabc", val) // OK: written to <base>/abc/abc/abcabc
> d.Write("abc", val)    // Error: attempted write to <base>/abc/abc, but it's a directory
> ```
>
> This will be addressed in an upcoming version of diskv.

Probably the most important design principle behind diskv is that your data is
always flatly available on the disk. diskv will never do anything that would
prevent you from accessing, copying, backing up, or otherwise interacting with
your data via common UNIX commandline tools.

The design is inspired by [Redis diskstore](http://groups.google.com/group/redis-db/browse_thread/thread/d444bc786689bde9?pli=1).
The [content-addressable-store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/content-addressable-store/cas.go)
example has a transform function that emulates its default behavior.

### Advanced path transformation

Use `AdvancedTransform` to control the file name, or to support slashes and
special characters in keys.

- It returns a `PathKey`: a path and a file name, both clean of any slashes or
  special characters.
- You must also provide its inverse, `InverseTransform`. Without it,
  `diskv.New` panics.

<details>
<summary>Example: the key <code>alpha/beta/gamma</code> becomes <code>alpha/beta/gamma.txt</code></summary>

```go
func AdvancedTransformExample(key string) *diskv.PathKey {
	path := strings.Split(key, "/")
	last := len(path) - 1
	return &diskv.PathKey{
		Path:     path[:last],
		FileName: path[last] + ".txt",
	}
}

// If you provide an AdvancedTransform, you must also provide its
// inverse:

func InverseTransformExample(pathKey *diskv.PathKey) (key string) {
	txt := pathKey.FileName[len(pathKey.FileName)-4:]
	if txt != ".txt" {
		panic("Invalid file found in storage folder!")
	}
	return strings.Join(pathKey.Path, "/") + pathKey.FileName[:len(pathKey.FileName)-4]
}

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

Set `CacheSizeMax` to a number of bytes; without it nothing is cached. A value
enters the cache when it is read, not when it is written. The cache is a simple
map with a `RWMutex`, which provides safe concurrent access.

### Adding order

diskv is a key-value store and therefore inherently unordered. Pass something
that satisfies the `diskv.Index` interface, and diskv keeps an index of the keys,
ordered by your `Less` function, which can be queried. A default implementation,
`BTreeIndex`, uses Google's [btree](https://github.com/google/btree) package:

```go
d := diskv.New(diskv.Options{
	BasePath:  "my-data-dir",
	Index:     &diskv.BTreeIndex{},
	IndexLess: func(a, b string) bool { return a < b },
})
first10 := d.Index.Keys("", 10) // the first 10 keys in order
```

### Adding compression

Set `Compression` to `diskv.NewGzipCompression()`, `diskv.NewZlibCompression()`
or your own implementation of the `diskv.Compression` interface. All writes and
reads then go through it. Note that data is cached compressed; the cost of
decompression is borne with each Read.

### Streaming

`WriteStream` takes an `io.Reader` and `ReadStream` returns an `io.ReadCloser`,
to allow very large data to be handled efficiently.

## Future plans

- Needs plenty of robust testing: huge datasets, etc...
- More thorough benchmarking
- Your suggestions for use-cases I haven't thought of

## Credits and contributions

Original idea, design and implementation: [Peter Bourgon](https://github.com/peterbourgon)<br>
Other collaborations: [Javier Peletier](https://github.com/jpeletier) ([Epic Labs](https://www.epiclabs.io))
