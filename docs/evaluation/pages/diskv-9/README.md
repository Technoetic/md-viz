# What is diskv?

Diskv (disk-vee) is a simple, persistent key-value store for programs written in
Go. It saves each value as an ordinary file on disk and can keep the values you
read in memory, so that the next read is fast.

<!-- md-viz:start:how-it-works -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
  <img src="docs/how-it-works.svg" width="640" alt="What Write, Read and Erase do with the key alpha. Write saves the value 123 as the file my-data-dir/alpha. The first Read takes it from the file and keeps a copy in the cache. The next Read takes the copy and skips the disk. Erase deletes the file and the copy">
</picture>
<!-- md-viz:end:how-it-works -->

[Installing](#installing) · [Usage](#usage) · [What else it can do](#what-else-it-can-do) · [Theory](#theory) · [Examples](https://github.com/peterbourgon/diskv/tree/2566386005f64f58f34e1ff32907800a64537e6a/examples)


# Installing

You need [Go][1] ([other ways to install it][2]). Then, in the folder of your
Go module:

```sh
go get github.com/peterbourgon/diskv/v3
```

[1]: https://go.dev/doc/install
[2]: https://go.dev/doc/install/source


# Usage

1. Save this as `main.go`. It writes, reads and erases the
   key from the picture:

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
	d.Write(key, []byte("123"))

	// Read the value back out of the store.
	value, _ := d.Read(key)
	fmt.Printf("%s\n", value)

	// Erase the key+value from the store (and the disk).
	d.Erase(key)
}
```

2. Run it with `go run .` and it prints `123`.
3. To see the file, remove the line `d.Erase(key)`, run it again and open
   `my-data-dir/alpha` with any tool.

`Write`, `Read` and `Erase` return an error, which this short example ignores.
[super-simple-store.go](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/super-simple-store/super-simple-store.go)
checks them.


# What else it can do

| You want | You use |
|---|---|
| [Files in subfolders](#basic-idea) | `Transform` |
| [Your own file names, or keys with slashes](#advanced-path-transformation) | `AdvancedTransform` and `InverseTransform` |
| [Fast repeated reads](#adding-a-cache) | `CacheSizeMax` |
| [Keys in order](#adding-order) | `Index` and `IndexLess` |
| [Smaller files](#adding-compression) | `Compression` |
| [Very large values](#streaming) | `WriteStream`, `ReadStream` |

All options and methods, with their comments, are in [diskv.go](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/diskv.go).


# Theory

## Basic idea

Diskv is a map of a key (`string`) to arbitrary data (`[]byte`). Each value is
one file with the same name as the key. Your `TransformFunction` takes the key
and returns the folders for that file (`[]string`):

<!-- md-viz:start:transforms -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/transforms-dark.svg">
  <img src="docs/transforms.svg" width="640" alt="Three transforms and the files they lead to. A Transform that returns no folders puts the key abcdef directly into the base directory. A Transform that returns ab, cd and ef puts it into ab/cd/ef/abcdef. An AdvancedTransform turns the key alpha/beta/gamma into alpha/beta/gamma.txt">
</picture>
<!-- md-viz:end:transforms -->

The simplest one puts all keys into the base directory:

```go
func SimpleTransform (key string) []string {
    return []string{}
}
```

The second one, two characters for each folder, is in the
[content-addressable-store example](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/examples/content-addressable-store/cas.go).
It emulates the default behavior of [Redis diskstore][3], which inspired the
design.

[3]: http://groups.google.com/group/redis-db/browse_thread/thread/d444bc786689bde9?pli=1

> [!WARNING]
> No key may lead to a path that is a folder for another key. With a function
> that splits on every 3 characters:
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

Use `AdvancedTransform` to choose the file name, or when keys contain slashes or
special characters. It returns a `PathKey`: the folders and the file name, both
without slashes or special characters. You must also provide its inverse, which
turns a `PathKey` back into the key.

<details>
<summary>Example: the key <code>alpha/beta/gamma</code> becomes the file <code>alpha/beta/gamma.txt</code></summary>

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
// inverse. Keys() also calls it for folders, so it must accept names
// without ".txt".

func InverseTransformExample(pathKey *diskv.PathKey) (key string) {
	name := strings.TrimSuffix(pathKey.FileName, ".txt")
	return strings.Join(append(pathKey.Path, name), "/")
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

`CacheSizeMax` is the size of the in-memory cache in bytes; without it nothing
is cached. A value enters the cache when it is read, not when it is written. The
cache is a Go map behind an RWMutex, so concurrent access is safe.

## Adding order

diskv is a key-value store and therefore inherently unordered. To query the keys
in order, set `Index` to something that satisfies the `diskv.Index` interface,
and `IndexLess` to the function that compares two keys. `BTreeIndex`, built on
Google's [btree][4] package, is the default implementation.

[4]: https://github.com/google/btree

## Adding compression

Set `Compression`, for example to `diskv.NewGzipCompression()` or
`diskv.NewZlibCompression()`, or to your own type with the `diskv.Compression`
interface. All writes and reads then pass through it. The cache holds the
compressed data, so each Read pays for the decompression.

## Streaming

`WriteStream` takes an `io.Reader` and `ReadStream` returns an `io.ReadCloser`,
to handle very large data efficiently.


# Future plans

 * Needs plenty of robust testing: huge datasets, etc...
 * More thorough benchmarking
 * Your suggestions for use-cases I haven't thought of


# Credits and contributions

Original idea, design and implementation: [Peter Bourgon](https://github.com/peterbourgon)
Other collaborations: [Javier Peletier](https://github.com/jpeletier) ([Epic Labs](https://www.epiclabs.io))

License: [MIT](https://github.com/peterbourgon/diskv/blob/2566386005f64f58f34e1ff32907800a64537e6a/LICENSE)
