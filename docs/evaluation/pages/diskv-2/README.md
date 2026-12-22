# What is diskv?

Diskv (disk-vee) is a simple, persistent key-value store written in the Go
language. It starts with an incredibly simple API for storing arbitrary data on
a filesystem by key, and builds several layers of performance-enhancing
abstraction on top.  The end result is a conceptually simple, but highly
performant, disk-backed storage system.

**One key is one file, and your function picks its folder:**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/key-to-file-dark.svg">
  <img src="docs/key-to-file-light.svg" width="680" alt="d.Write with the key abcabc. If the transform returns an empty list, the file is my-data-dir/abcabc. If it returns abc, abc, the file is my-data-dir/abc/abc/abcabc.">
</picture>

Everything else is optional. Start with a folder name, then add what you need:

| You want | Set in `diskv.Options` |
|---|---|
| [Files spread over subfolders](#basic-idea) | `Transform` |
| [Slashes in keys, or your own file names](#advanced-path-transformation) | `AdvancedTransform` and `InverseTransform` |
| [Repeat reads from memory](#adding-a-cache) | `CacheSizeMax`, in bytes |
| [Keys in order](#adding-order) | `Index` and `IndexLess` |
| [Compressed files](#adding-compression) | `Compression` |
| Atomic writes | `TempDir`, on the same partition as `BasePath` |

For very large values, use the [streaming methods](#streaming).


# Installing

Install [Go 1][3], either [from source][4] or [with a prepackaged binary][5].
Then,

```bash
$ go get github.com/peterbourgon/diskv/v3
```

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

More complex examples can be found in the [examples](https://github.com/peterbourgon/diskv/tree/2566386005f64f58f34e1ff32907800a64537e6a/examples) subdirectory:

| Example | Where a value ends up |
|---|---|
| [Super simple store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/super-simple-store/super-simple-store.go) | One folder, file named after the key |
| [Content-addressable store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/content-addressable-store/cas.go) | Key is the MD5 of the value, with a folder for every 2 characters |
| [Git-like store](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/git-like-store/git-like-store.go) | Hashes go under `objects/`, other keys follow their slashes |
| [Advanced transform](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/advanced-transform/advanced-transform.go) | `alpha/beta/gamma` becomes `alpha/beta/gamma.txt` |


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

[6]: http://groups.google.com/group/redis-db/browse_thread/thread/d444bc786689bde9?pli=1

> [!TIP]
> Probably the most important design principle behind diskv is that **your data is
> always flatly available on the disk**. diskv will never do anything that would
> prevent you from accessing, copying, backing up, or otherwise interacting with
> your data via common UNIX commandline tools.

> [!WARNING]
> Your TransformFunc should ensure that **one valid key doesn't transform to a
> subset of another valid key**. That is, it shouldn't be possible to construct
> valid keys that resolve to directory names.

As a concrete example, if your TransformFunc splits on every 3 characters, then

```go
d.Write("abcabc", val) // OK: written to <base>/abc/abc/abcabc
d.Write("abc", val)    // Error: attempted write to <base>/abc/abc, but it's a directory
```

```text
<base>/
└── abc/
    └── abc/          <- the key "abc" needs a file here, but this is a directory
        └── abcabc    <- the key "abcabc" is stored here
```

This will be addressed in an upcoming version of diskv.

## Advanced path transformation

If you need more control over the file name written to disk or if you want to support
slashes in your key name or special characters in the keys, you can use the
AdvancedTransform property. You must supply a function that returns
a special PathKey structure, which is a breakdown of a path and a file name. Strings
returned must be clean of any slashes or special characters.

The example below stores the key `alpha/beta/gamma` in the file `alpha/beta/gamma.txt`.
If you provide an AdvancedTransform, you must also provide its inverse,
which turns the path back into the key.

<details>
<summary><b>Show the code for both functions</b></summary>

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

Reads try the memory first. Writes always go to the disk and drop the cached copy,
so the next read fills the cache again:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/read-write-dark.svg">
  <img src="docs/read-write-light.svg" width="680" alt="Write compresses the value if compression is set, stores it on disk and drops the cached copy. Read takes the value from the memory cache if it is there, without touching the disk. Otherwise it reads the file and fills the cache. Either way, the value is decompressed first if compression is set.">
</picture>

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
