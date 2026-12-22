# IDB-Keyval

[![npm](https://img.shields.io/npm/v/idb-keyval.svg)](https://www.npmjs.com/package/idb-keyval)

This is a super-simple promise-based keyval store implemented with IndexedDB, originally based on [async-storage by Mozilla](https://github.com/mozilla-b2g/gaia/blob/master/shared/js/async_storage.js).

It's small and tree-shakeable. If you only use get/set, the library is 295 bytes (brotli'd), if you use all methods it's 573 bytes.

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/idea-dark.svg">
  <img src="docs/idea.svg" width="640" alt="idb-keyval stores values under keys in IndexedDB and reads them back. set(123, 456) and set(&#x27;hello&#x27;, &#x27;world&#x27;) make two rows in the store. get(&#x27;hello&#x27;) then gives &#x27;world&#x27;, keys() gives both keys, values() both values and entries() both pairs">
</picture>
<!-- md-viz:end:idea -->

[Quick start](#quick-start) · [Methods](#methods) · [Size and alternatives](#size-and-alternatives) · [Installing](#installing) · [Usage](#usage) · [Custom stores](#custom-stores)

## Quick start

1. Install it with npm, or load it [from jsDelivr](#all-bundles) without a build step.

   ```sh
   npm install idb-keyval
   ```

2. Store the two pairs from the picture and read them back.

   ```js
   import { set, get, entries } from 'idb-keyval';

   await set(123, 456);
   await set('hello', 'world');

   console.log(await get('hello')); // logs: "world"
   console.log(await entries()); // logs: [[123, 456], ['hello', 'world']]
   ```

## Methods

| You want to | You use |
| --- | --- |
| Store a value under a key | [`set`](#set) |
| Read the value of a key | [`get`](#get) |
| Set, get or delete many keys at once, faster than one by one | [`setMany`](#setmany), [`getMany`](#getmany), [`delMany`](#delmany) |
| Transform a value, eg increment a number | [`update`](#update) |
| Delete a particular key | [`del`](#del) |
| Clear all values | [`clear`](#clear) |
| Get everything in the store | [`entries`](#entries), [`keys`](#keys), [`values`](#values) |
| Use another database or store name | [`createStore`](#custom-stores) |

## Size and alternatives

<!-- md-viz:start:size -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/size-dark.svg">
  <img src="docs/size.svg" width="640" alt="Size of idb-keyval and the two alternatives. Shorter is better. idb-keyval, get and set: 295 bytes; idb-keyval, all methods: 573 bytes; IDB: 1k; localForage: ~7k">
</picture>
<!-- md-viz:end:size -->

[localForage](https://github.com/localForage/localForage) offers similar functionality, but supports older browsers with broken/absent IDB implementations. Because of that, it's orders of magnitude bigger (~7k).

This is only a keyval store. If you need to do more complex things like iteration & indexing, check out [IDB on NPM](https://www.npmjs.com/package/idb) (a little heavier at 1k). The first example in its README is how to create a keyval store.

## Installing

### Recommended: Via npm + webpack/rollup/parcel/etc

```sh
npm install idb-keyval
```

Now you can require/import `idb-keyval`:

```js
import { get, set } from 'idb-keyval';
```

<details>
<summary>IE10/11: the compat version and a Promise polyfill</summary>

If you're targeting IE10/11, use the compat version, and import a `Promise` polyfill.

```js
// Import a Promise polyfill
import 'es6-promise/auto';
import { get, set } from 'idb-keyval/compat';
```

</details>

### All bundles

<details>
<summary>Which file to import if you need to force one: ES module, CommonJS, UMD, older browsers</summary>

A well-behaved bundler should automatically pick the ES module or the CJS module depending on what it supports, but if you need to force it either way:

- `idb-keyval/dist/index.js` EcmaScript module.
- `idb-keyval/dist/index.cjs` CommonJS module.

Legacy builds:

- `idb-keyval/compat` transpiled for older browsers; a well-behaved bundler will pick the ES module or CJS module as appropriate.
- `idb-keyval/umd` UMD module, transpiled for older browsers; a well-behaved bundler will pick the appropriate module.
- `idb-keyval/dist/compat.js` EcmaScript module, transpiled for older browsers.
- `idb-keyval/dist/compat.cjs` CommonJS module, transpiled for older browsers.
- `idb-keyval/dist/umd.js` UMD module, also transpiled for older browsers.

</details>

These built versions are also available on jsDelivr, e.g.:

```html
<script src="https://cdn.jsdelivr.net/npm/idb-keyval@6/dist/umd.js"></script>
<!-- Or in modern browsers: -->
<script type="module">
  import { get, set } from 'https://cdn.jsdelivr.net/npm/idb-keyval@6/+esm';
</script>
```

## Usage

### set:

```js
import { set } from 'idb-keyval';

set('hello', 'world');
```

Since this is IDB-backed, you can store anything structured-clonable (numbers, arrays, objects, dates, blobs etc), although old Edge doesn't support `null`. Keys can be numbers, strings, `Date`s, (IDB also allows arrays of those values, but IE doesn't support it).

All methods return promises:

```js
import { set } from 'idb-keyval';

set('hello', 'world')
  .then(() => console.log('It worked!'))
  .catch((err) => console.log('It failed!', err));
```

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
import { set, setMany } from 'idb-keyval';

// Instead of:
Promise.all([set(123, 456), set('hello', 'world')])
  .then(() => console.log('It worked!'))
  .catch((err) => console.log('It failed!', err));

// It's faster to do:
setMany([
  [123, 456],
  ['hello', 'world'],
])
  .then(() => console.log('It worked!'))
  .catch((err) => console.log('It failed!', err));
```

This operation is also atomic – if one of the pairs can't be added, none will be added.

### getMany:

Get many keys at once. This is faster than calling `get` multiple times. Resolves with an array of values.

```js
import { get, getMany } from 'idb-keyval';

// Instead of:
Promise.all([get(123), get('hello')]).then(([firstVal, secondVal]) =>
  console.log(firstVal, secondVal),
);

// It's faster to do:
getMany([123, 'hello']).then(([firstVal, secondVal]) =>
  console.log(firstVal, secondVal),
);
```

### update:

<!-- md-viz:start:update -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/update-dark.svg">
  <img src="docs/update.svg" width="640" alt="Two calls add 1 to the same counter: get and set end at 1, update ends at 2. With get and set, both calls read undefined before either writes, so both write 1. With update, the second call waits for the first and turns 1 into 2">
</picture>
<!-- md-viz:end:update -->

Transforming a value (eg incrementing a number) using `get` and `set` is risky, as both `get` and `set` are async and non-atomic:

```js
// Don't do this:
import { get, set } from 'idb-keyval';

get('counter').then((val) =>
  set('counter', (val || 0) + 1),
);

get('counter').then((val) =>
  set('counter', (val || 0) + 1),
);
```

With the above, both `get` operations will complete first, each returning `undefined`, then each set operation will be setting `1`. You could fix the above by queuing the second `get` on the first `set`, but that isn't always feasible across multiple pieces of code. Instead:

```js
// Instead:
import { update } from 'idb-keyval';

update('counter', (val) => (val || 0) + 1);
update('counter', (val) => (val || 0) + 1);
```

This will queue the updates automatically, so the first `update` set the `counter` to `1`, and the second `update` sets it to `2`.

### del:

Delete a particular key from the store.

```js
import { del } from 'idb-keyval';

del('hello');
```

### delMany:

Delete many keys at once. This is faster than calling `del` multiple times.

```js
import { del, delMany } from 'idb-keyval';

// Instead of:
Promise.all([del(123), del('hello')])
  .then(() => console.log('It worked!'))
  .catch((err) => console.log('It failed!', err));

// It's faster to do:
delMany([123, 'hello'])
  .then(() => console.log('It worked!'))
  .catch((err) => console.log('It failed!', err));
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
