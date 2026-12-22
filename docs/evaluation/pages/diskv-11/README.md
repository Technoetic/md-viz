# What is diskv?

Diskv (disk-vee) is a simple, persistent key-value store written in the Go
language. It starts with an incredibly simple API for storing arbitrary data on
a filesystem by key, and builds several layers of performance-enhancing
abstraction on top.  The end result is a conceptually simple, but highly
performant, disk-backed storage system.

This is what the three calls of the [first example](#usage) do. As long as the
value is in memory, further Reads don't touch the disk.

<!-- md-viz:start:write-read-erase -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/write-read-erase-dark.svg">
  <img src="docs/write-read-erase.svg" width="640" alt="What Write, Read and Erase of the key alpha do to the disk and to the cache. Write puts the value 123 into the file my-data-dir/alpha. Read returns it and keeps a copy in the memory cache. Erase removes the file and the copy">
</picture>
<!-- md-viz:end:write-read-erase -->

[Installing](#installing) · [Usage](#usage) · [Options](#options) ·
[Keys and folders](#basic-idea) · [Examples](https://github.com/peterbourgon/diskv/tree/2566386005f64f58f34e1ff32907800a64537e6a/examples) · [Future plans](#future-plans)


# Installing

1. Install [Go 1][3], either [from source][4] or [with a prepackaged binary][5].
2. In the folder of your program, start a Go module if there is none yet:
   `go mod init example`. Then,

   ```bash
   $ go get github.com/peterbourgon/diskv/v3
   ```

3. Save the program below as `main.go` and start it with `go run main.go`. It
   prints `[49 50 51]`, the three bytes of `123`.

[3]: http://golang.org
[4]: http://golang.org/doc/install/source
[5]: http://golang.org/doc/install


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
	fmt.Printf("%v\n", value)

	// Erase the key+value from the store (and the disk).
	d.Erase(key)
}
```

The value is a plain file. Leave out `d.Erase(key)`, and you can look at it:

```console
$ cat my-data-dir/alpha
123
```

More complex examples can be found in the ["examples" subdirectory](https://github.com/peterbourgon/diskv/tree/2566386005f64f58f34e1ff32907800a64537e6a/examples).

## Options

All of them are optional fields of `diskv.Options`, except the two stream methods.

| You want | You use |
|---|---|
| [Spread the files over folders](#basic-idea) | `Transform` |
| [Slashes in keys, or your own file names](#advanced-path-transformation) | `AdvancedTransform` with `InverseTransform` |
| [Keep values in memory after a Read](#adding-a-cache) | `CacheSizeMax`, in bytes |
| [Get the keys in order](#adding-order) | `Index` with `IndexLess` |
| [Compress the files](#adding-compression) | `Compression`, for example `diskv.NewGzipCompression()` |
| [Handle very large data](#streaming) | `ReadStream`, `WriteStream` |


# Theory

## Basic idea

At its core, diskv is a map of a key (`string`) to arbitrary data (`[]byte`).
The data is written to a single file on disk, with the same name as the key.
The key determines where that file will be stored, via a user-provided
`TransformFunc`, which takes a key and returns a slice (`[]string`)
corresponding to a path list where the key file will be stored. The simplest
TransformFunc,

```go
func SimpleTransform (key string) []string {
    return []string{}
}
```

will place all keys in the same, base directory. The design is inspired by
[Redis diskstore][6]; a TransformFunc which emulates the default diskstore
behavior is available in the content-addressable-storage example.

The same store with three different transforms, each with a key from this page:

<!-- md-viz:start:key-to-path -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/key-to-path-dark.svg">
  <img src="docs/key-to-path.svg" width="640" alt="Three transform functions and the folders and files that they make from a key. An empty path puts the key alpha into the file my-data-dir/alpha. A split after every 3 characters puts abcabc into my-data-dir/abc/abc/abcabc. An AdvancedTransform that splits at the slashes puts alpha/beta/gamma into my-data-dir/alpha/beta/gamma.txt">
</picture>
<!-- md-viz:end:key-to-path -->

[6]: http://groups.google.com/group/redis-db/browse_thread/thread/d444bc786689bde9?pli=1

> [!WARNING]
> **Note** that your TransformFunc should ensure that one valid key doesn't
> transform to a subset of another valid key. That is, it shouldn't be possible
> to construct valid keys that resolve to directory names. As a concrete example,
> if your TransformFunc splits on every 3 characters, then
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

## Advanced path transformation

If you need more control over the file name written to disk or if you want to support
slashes in your key name or special characters in the keys, you can use the
AdvancedTransform property. You must supply a function that returns
a special PathKey structure, which is a breakdown of a path and a file name. Strings
returned must be clean of any slashes or special characters:

<details>
<summary>The code that stores <code>alpha/beta/gamma</code> in <code>alpha/beta/gamma.txt</code></summary>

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

An in-memory caching layer is provided by combining the BasicStore
functionality with a simple map structure, and keeping it up-to-date as
appropriate. Since the map structure in Go is not threadsafe, it's combined
with a RWMutex to provide safe concurrent access.

## Adding order

diskv is a key-value store and therefore inherently unordered. An ordering
system can be injected into the store by passing something which satisfies the
diskv.Index interface. (A default implementation, using Google's
[btree][7] package, is provided.) Basically, diskv keeps an ordered (by a
user-provided Less function) index of the keys, which can be queried.

[7]: https://github.com/google/btree

## Adding compression

Something which implements the diskv.Compression interface may be passed
during store creation, so that all Writes and Reads are filtered through
a compression/decompression pipeline. Several default implementations,
using stdlib compression algorithms, are provided. Note that data is cached
compressed; the cost of decompression is borne with each Read.

## Streaming

diskv also now provides ReadStream and WriteStream methods, to allow very large
data to be handled efficiently.


# Future plans

 * Needs plenty of robust testing: huge datasets, etc...
 * More thorough benchmarking
 * Your suggestions for use-cases I haven't thought of


# Credits and contributions

Original idea, design and implementation: [Peter Bourgon](https://github.com/peterbourgon)
Other collaborations: [Javier Peletier](https://github.com/jpeletier) ([Epic Labs](https://www.epiclabs.io))
