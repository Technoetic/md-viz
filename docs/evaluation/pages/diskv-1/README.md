# What is diskv?

Diskv (disk-vee) is a persistent key-value store for Go programs: you write
bytes under a key, and diskv keeps them in one file on disk. Caching, ordering
and compression are optional.

<!-- md-viz:start:key-to-file -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/key-to-file-dark.svg">
  <img src="docs/key-to-file.svg" width="640" alt="Every key becomes one ordinary file, and you decide where. No transform: alpha is stored in base/alpha. Transform with a folder for every 3 characters: abcabc is stored in base/abc/abc/abcabc. AdvancedTransform: alpha/beta/gamma is stored in base/alpha/beta/gamma.txt">
</picture>
<!-- md-viz:end:key-to-file -->

Your data is always flatly available on the disk. diskv will never do anything
that would prevent you from accessing, copying, backing up, or otherwise
interacting with it via common UNIX command-line tools.


# Installing

Install [Go](https://go.dev/doc/install). Then, in the folder of your Go module:

```sh
go get github.com/peterbourgon/diskv/v3
```


# Usage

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
	fmt.Printf("%v\n", value) // [49 50 51]

	// Erase the key+value from the store (and the disk).
	d.Erase(key)
}
```

All options may be left out. Set the ones you need:

| I want to | Set in `diskv.Options` |
|---|---|
| choose the folder of the store | `BasePath` (default `"diskv"`) |
| [spread the files over subfolders](#basic-idea) | `Transform` |
| [use slashes in keys, or other file names](#advanced-path-transformation) | `AdvancedTransform` and `InverseTransform` |
| [read repeated values from memory](#adding-a-cache) | `CacheSizeMax`, in bytes (default 0: no cache) |
| [list the keys in order](#adding-order) | `Index` and `IndexLess` |
| [save disk space](#adding-compression) | `Compression` |

Complete programs:
[simple store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/super-simple-store/super-simple-store.go),
[content-addressable store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/content-addressable-store/cas.go),
[Git-like store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/git-like-store/git-like-store.go),
[advanced transform](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/advanced-transform/advanced-transform.go).
All methods: [package documentation](https://pkg.go.dev/github.com/peterbourgon/diskv/v3).


# Theory

## Basic idea

At its core, diskv is a map of a key (`string`) to arbitrary data (`[]byte`).
The data is written to a single file on disk, with the same name as the key.
Your `Transform` function decides in which folder: it takes the key and returns
the list of folders (`[]string`) below the base directory. The simplest one
places all keys in the base directory itself:

```go
func SimpleTransform (key string) []string {
    return []string{}
}
```

The design is inspired by [Redis diskstore][6]; a transform function which
emulates the default diskstore behavior is available in the
[content-addressable store example](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/content-addressable-store/cas.go).

[6]: http://groups.google.com/group/redis-db/browse_thread/thread/d444bc786689bde9?pli=1

> [!WARNING]
> Make sure that no valid key resolves to a folder that another key needs.
> With a transform that splits on every 3 characters, the second write fails:
>
> ```go
> d.Write("abcabc", val) // OK: written to <base>/abc/abc/abcabc
> d.Write("abc", val)    // Error: attempted write to <base>/abc/abc, but it's a directory
> ```
>
> This will be addressed in an upcoming version of diskv.

## Advanced path transformation

If you need more control over the file name written to disk or if you want to support
slashes in your key name or special characters in the keys, use the
`AdvancedTransform` option. Your function returns a `PathKey`, which is a
breakdown of a path and a file name. The returned strings must be clean of any
slashes or special characters. You must also provide the inverse function.

<details>
<summary>Example: the key <code>alpha/beta/gamma</code> is stored in <code>alpha/beta/gamma.txt</code></summary>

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

## Adding a cache

<!-- md-viz:start:read-write -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/read-write-dark.svg">
  <img src="docs/read-write.svg" width="640" alt="Repeated reads do not touch the disk. With cache and compression on: a write goes compressed to the file and drops the old cached copy. The first read takes the file and keeps a copy in the cache. The next read comes from the cache. Each read decompresses">
</picture>
<!-- md-viz:end:read-write -->

The cache is a simple map in memory. A value that is larger than `CacheSizeMax`
is not cached, and when the cache is full, entries are removed in arbitrary
order. Since the map structure in Go is not threadsafe, it's combined with a
RWMutex to provide safe concurrent access.

## Adding order

diskv is a key-value store and therefore inherently unordered. To query the
keys in order, pass something which satisfies the `diskv.Index` interface,
together with your own `IndexLess` function that compares two keys. A default
implementation, `diskv.BTreeIndex`, uses Google's [btree][7] package.

[7]: https://github.com/google/btree

## Adding compression

Pass something which implements the `diskv.Compression` interface when you
create the store, and all writes and reads go through it. gzip and zlib from
the standard library are ready to use: `diskv.NewGzipCompression()` and
`diskv.NewZlibCompression()`. Data is cached compressed, so the cost of
decompression is borne with each read.

## Streaming

`ReadStream` and `WriteStream` handle very large data efficiently.


# Future plans

 * Needs plenty of robust testing: huge datasets, etc...
 * More thorough benchmarking
 * Your suggestions for use-cases I haven't thought of


# Credits and contributions

Original idea, design and implementation: [Peter Bourgon](https://github.com/peterbourgon)

Other collaborations: [Javier Peletier](https://github.com/jpeletier) ([Epic Labs](https://www.epiclabs.io))

License: [MIT](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/LICENSE)
