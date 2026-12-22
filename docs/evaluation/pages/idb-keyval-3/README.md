# IDB-Keyval

[![npm](https://img.shields.io/npm/v/idb-keyval.svg)](https://www.npmjs.com/package/idb-keyval)

A super-simple promise-based keyval store for the browser, implemented with IndexedDB. You save a value under a key and read it back later, without writing any IndexedDB code.

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/idea-dark.svg">
  <img src="docs/idea.svg" width="640" alt="set() writes a key and its value into IndexedDB, get() reads the value back after a reload. A page calls set(123, 456) and set(&#x27;hello&#x27;, &#x27;world&#x27;). IndexedDB then holds two rows. After a reload, get(&#x27;hello&#x27;) gives &#x27;world&#x27; and keys() gives [123, &#x27;hello&#x27;]">
</picture>
<!-- md-viz:end:idea -->

[Installing](#installing) · [Size and alternatives](#size-and-alternatives) · [All methods](#usage) · [Bundles and CDN](#all-bundles) · [Custom stores](https://github.com/jakearchibald/idb-keyval/blob/17a69a1165bef486d88950cb47d3913744f038ac/custom-stores.md)

## Installing

### Recommended: Via npm + webpack/rollup/parcel/etc

1. Install the package:

   ```sh
   npm install idb-keyval
   ```

2. Import the methods you need and call them:

   ```js
   import { get, keys, set } from 'idb-keyval';

   await set(123, 456);
   await set('hello', 'world');

   await get('hello'); // 'world'
   await keys(); // [123, 'hello']
   ```

No bundler? Load it [from a CDN](#all-bundles). Targeting IE10/11? Use the [compat version](#ie1011).

## Size and alternatives

It's small and tree-shakeable: methods you don't import don't end up in your bundle.

<!-- md-viz:start:size -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/size-dark.svg">
  <img src="docs/size.svg" width="640" alt="All 11 methods of idb-keyval fit in 573 bytes. Library size, shorter is better. idb-keyval, get and set: 295 bytes; idb-keyval, all methods: 573 bytes; idb: ~1k; localForage: ~7k">
</picture>
<!-- md-viz:end:size -->

| You need | Use |
|---|---|
| Only keys and values | `idb-keyval` |
| More complex things like iteration & indexing | [IDB on NPM](https://www.npmjs.com/package/idb). The first example in its README is how to create a keyval store |
| Older browsers with broken/absent IDB implementations | [localForage](https://github.com/localForage/localForage), which offers similar functionality |

## Usage

| You want to | You use |
|---|---|
| Save a value | [`set(key, value)`](#set) |
| Read a value | [`get(key)`](#get) |
| Save or read many at once, faster | [`setMany(entries)`](#setmany), [`getMany(keys)`](#getmany) |
| Change a value based on the old one | [`update(key, updater)`](#update) |
| Delete one, many or all | [`del(key)`](#del), [`delMany(keys)`](#delmany), [`clear()`](#clear) |
| List what is stored | [`entries()`](#entries), [`keys()`](#keys), [`values()`](#values) |
| Use another database or store name | [`createStore(dbName, storeName)`](#custom-stores) |

All methods except `createStore` return promises:

```js
import { set } from 'idb-keyval';

set('hello', 'world')
  .then(() => console.log('It worked!'))
  .catch((err) => console.log('It failed!', err));
```

### set:

```js
import { set } from 'idb-keyval';

set('hello', 'world');
```

Since this is IDB-backed, these types work:

- **Values:** anything structured-clonable (numbers, arrays, objects, dates, blobs etc), although old Edge doesn't support `null`.
- **Keys:** numbers, strings, `Date`s. IDB also allows arrays of those values, but IE doesn't support it.

### get:

```js
import { get } from 'idb-keyval';

// logs: "world"
get('hello').then((val) => console.log(val));
```

If there is no 'hello' key, then `val` will be `undefined`.

### setMany:

Set many keyval pairs at once. This is faster than calling `set` multiple times.

```js
import { setMany } from 'idb-keyval';

setMany([
  [123, 456],
  ['hello', 'world'],
]);
```

This operation is also atomic – if one of the pairs can't be added, none will be added.

### getMany:

Get many keys at once. This is faster than calling `get` multiple times. Resolves with an array of values.

```js
import { getMany } from 'idb-keyval';

// logs: 456 "world"
getMany([123, 'hello']).then(([firstVal, secondVal]) =>
  console.log(firstVal, secondVal),
);
```

### update:

Transforming a value (eg incrementing a number) using `get` and `set` is risky, as both are async and non-atomic. `update` queues the changes automatically:

<!-- md-viz:start:update -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/update-dark.svg">
  <img src="docs/update.svg" width="640" alt="Two increments: get and set lose one, update counts both. With get and set, both calls read undefined before either writes, so both write 1 and the counter ends at 1. With update, the second call waits for the first and the counter ends at 2">
</picture>
<!-- md-viz:end:update -->

```js
import { update } from 'idb-keyval';

update('counter', (val) => (val || 0) + 1);
update('counter', (val) => (val || 0) + 1);
```

<details>
<summary>The code that loses one increment</summary>

```js
// Don't do this:
import { get, set } from 'idb-keyval';

get('counter').then((val) => set('counter', (val || 0) + 1));
get('counter').then((val) => set('counter', (val || 0) + 1));
```

You could fix this by queuing the second `get` on the first `set`, but that isn't always feasible across multiple pieces of code.

</details>

### del:

Delete a particular key from the store.

```js
import { del } from 'idb-keyval';

del('hello');
```

### delMany:

Delete many keys at once. This is faster than calling `del` multiple times.

```js
import { delMany } from 'idb-keyval';

delMany([123, 'hello']);
```

### clear:

Clear all values in the store.

```js
import { clear } from 'idb-keyval';

clear();
```

### entries:

Get all entries in the store. Each entry is an array of `[key, value]`.

```js
import { entries } from 'idb-keyval';

// logs: [[123, 456], ['hello', 'world']]
entries().then((entries) => console.log(entries));
```

### keys:

Get all keys in the store.

```js
import { keys } from 'idb-keyval';

// logs: [123, 'hello']
keys().then((keys) => console.log(keys));
```

### values:

Get all values in the store.

```js
import { values } from 'idb-keyval';

// logs: [456, 'world']
values().then((values) => console.log(values));
```

### Custom stores:

By default, the methods above use an IndexedDB database named `keyval-store` and an object store named `keyval`. If you want to use something different, see [custom stores](https://github.com/jakearchibald/idb-keyval/blob/17a69a1165bef486d88950cb47d3913744f038ac/custom-stores.md).

## All bundles

Without a bundler, load a built version from jsDelivr:

```html
<script src="https://cdn.jsdelivr.net/npm/idb-keyval@6/dist/umd.js"></script>
<script>
  idbKeyval.set('hello', 'world');
</script>
<!-- Or in modern browsers: -->
<script type="module">
  import { get, set } from 'https://cdn.jsdelivr.net/npm/idb-keyval@6/+esm';
</script>
```

### IE10/11

Use the compat version, and import a `Promise` polyfill:

```js
// Import a Promise polyfill
import 'es6-promise/auto';
import { get, set } from 'idb-keyval/compat';
```

### Choosing a file yourself

A well-behaved bundler should automatically pick the ES module or the CJS module depending on what it supports. That also holds for `idb-keyval/compat` and `idb-keyval/umd`.

<details>
<summary>All paths, if you need to force one</summary>

| Path | What it is |
|---|---|
| `idb-keyval/dist/index.js` | EcmaScript module |
| `idb-keyval/dist/index.cjs` | CommonJS module |
| `idb-keyval/compat` | Transpiled for older browsers, ES module or CJS module as appropriate |
| `idb-keyval/umd` | UMD module, transpiled for older browsers |
| `idb-keyval/dist/compat.js` | EcmaScript module, transpiled for older browsers |
| `idb-keyval/dist/compat.cjs` | CommonJS module, transpiled for older browsers |
| `idb-keyval/dist/umd.js` | UMD module, transpiled for older browsers |

</details>

## Origin

Originally based on [async-storage by Mozilla](https://github.com/mozilla-b2g/gaia/blob/master/shared/js/async_storage.js).
