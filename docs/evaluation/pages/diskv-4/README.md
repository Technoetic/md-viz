# diskv

Diskv (disk-vee) is a key-value store for Go programs that keeps each value in
an ordinary file on disk. You decide how keys map to folders, and you can add an
in-memory cache, sorted keys and compression.

<!-- md-viz:start:keys -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/keys-to-files-dark.svg">
  <img src="docs/keys-to-files.svg" width="640" alt="Every key becomes one file, and your function picks its folder. Without a function, alpha is stored as alpha. With a folder for every 3 characters, abcabc is stored as abc/abc/abcabc. With .txt added, alpha/beta/gamma becomes alpha/beta/gamma.txt">
</picture>
<!-- md-viz:end:keys -->

Your data is always flatly available on the disk: diskv never does anything that
would prevent you from accessing, copying or backing it up with common UNIX
command-line tools.


## Installing

Install [Go](https://go.dev/doc/install), either prepackaged or
[from source](https://go.dev/doc/install/source). Then, in your module:

```sh
go get github.com/peterbourgon/diskv/v3
```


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

> [!WARNING]
> `EraseAll` deletes the whole `BasePath` folder, including files that diskv did
> not write. Give diskv a folder of its own.

All options are optional. Set the ones you need:

| You want | Set in `diskv.Options` |
|---|---|
| Another folder than `diskv` | `BasePath` |
| [Subfolders](#basic-idea) | `Transform` |
| [Other file names, or keys with slashes](#advanced-path-transformation) | `AdvancedTransform` and `InverseTransform` |
| [Faster repeated reads](#adding-a-cache) | `CacheSizeMax`, in bytes |
| [Keys in order](#adding-order) | `Index` and `IndexLess` |
| [Smaller files](#adding-compression) | `Compression` |
| Atomic writes | `TempDir`, on the same partition as `BasePath` |

The calls are listed in the
[package documentation](https://pkg.go.dev/github.com/peterbourgon/diskv/v3).
Complete programs:

| Example | Shows |
|---|---|
| [super-simple-store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/super-simple-store/super-simple-store.go) | Write, read and erase one key |
| [content-addressable-store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/content-addressable-store/cas.go) | MD5 sums as keys, one folder for every 2 characters |
| [advanced-transform](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/advanced-transform/advanced-transform.go) | Keys with slashes, files that end in `.txt` |
| [git-like-store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/git-like-store/git-like-store.go) | Hashes under `objects/`, like Git |


## Theory

### Basic idea

At its core, diskv is a map of a key (`string`) to arbitrary data (`[]byte`).
The data is written to a single file on disk, with the same name as the key.
A `TransformFunction` that you provide takes the key and returns the list of
folders (`[]string`) for that file. The simplest one places all keys in the same
base directory:

```go
func SimpleTransform(key string) []string {
	return []string{}
}
```

The design is inspired by
[Redis diskstore](https://groups.google.com/group/redis-db/browse_thread/thread/d444bc786689bde9?pli=1).
A transform function that emulates the default diskstore behavior is in the
[content-addressable-store example](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/content-addressable-store/cas.go).

> [!IMPORTANT]
> No key may turn into a folder that another key needs. If your function splits
> on every 3 characters, `abcabc` and `abc` collide:
>
> ```go
> d.Write("abcabc", val) // OK: written to <base>/abc/abc/abcabc
> d.Write("abc", val)    // Error: attempted write to <base>/abc/abc, but it's a directory
> ```
>
> This will be addressed in an upcoming version of diskv.

### Advanced path transformation

If you need more control over the file name written to disk or if you want to support
slashes in your key name or special characters in the keys, you can use the
`AdvancedTransform` property. You must supply a function that returns
a special `PathKey` structure, which is a breakdown of a path and a file name. Strings
returned must be clean of any slashes or special characters. You must also
provide the inverse function; without it, `diskv.New` panics.

<details>
<summary>Example: store the key <code>alpha/beta/gamma</code> as <code>alpha/beta/gamma.txt</code></summary>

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

Set `CacheSizeMax` to the number of bytes that diskv may keep in memory. Without
it, every read goes to the disk.

<!-- md-viz:start:cache -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/cache-dark.svg">
  <img src="docs/cache.svg" width="640" alt="With a cache, repeated Reads skip the disk. Write puts the value into the file and drops the old copy in memory. The first Read reads the file and keeps a copy in memory. The next Read uses the copy and does not touch the disk">
</picture>
<!-- md-viz:end:cache -->

A value larger than `CacheSizeMax` is never cached. When the cache is full,
diskv drops other values in arbitrary order. The cache is protected by an
`RWMutex`, so concurrent access is safe.

### Adding order

diskv is a key-value store and therefore inherently unordered. An ordering
system can be injected into the store by passing something which satisfies the
`diskv.Index` interface. A default implementation, `BTreeIndex`, uses Google's
[btree](https://github.com/google/btree) package. Basically, diskv keeps an
index of the keys, ordered by the `IndexLess` function you provide, which can be
queried.

### Adding compression

Something which implements the `diskv.Compression` interface may be passed
during store creation, so that all writes and reads are filtered through
a compression/decompression pipeline. `NewGzipCompression` and
`NewZlibCompression` use the algorithms of the standard library. Note that data
is cached compressed; the cost of decompression is borne with each read.

### Streaming

`ReadStream` and `WriteStream` handle very large data efficiently.


## Future plans

 * Needs plenty of robust testing: huge datasets, etc...
 * More thorough benchmarking
 * Your suggestions for use-cases I haven't thought of


## Credits and contributions

Original idea, design and implementation: [Peter Bourgon](https://github.com/peterbourgon)

Other collaborations: [Javier Peletier](https://github.com/jpeletier) ([Epic Labs](https://www.epiclabs.io))

License: [MIT](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/LICENSE)
