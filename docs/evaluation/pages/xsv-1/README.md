# xsv

xsv is a command line program for indexing, slicing, analyzing, splitting and
joining CSV files, including files with millions of rows. You build an answer
by connecting small commands with pipes.

> [!IMPORTANT]
> `xsv` is now unmaintained. In lieu of it, I'd recommend either
> [qsv](https://github.com/dathere/qsv) or
> [xan](https://github.com/medialab/xan).

<!-- md-viz:start:pipeline -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pipeline-dark.svg">
  <img src="docs/pipeline.svg" width="640" alt="A pipeline of xsv commands: 3,173,958 rows with 7 columns go in, search keeps 47,980 rows with a population, select keeps 3 columns, sample draws 10 rows, and table prints them as an aligned table.">
</picture>
<!-- md-viz:end:pipeline -->

## First steps

1. Install xsv with [Cargo](https://doc.rust-lang.org/cargo/getting-started/installation.html),
   or take a ready-made binary for Windows, Linux or macOS from the
   [latest release](https://github.com/BurntSushi/xsv/releases/latest).
   There are [more ways to install](#installation).

   ```sh
   cargo install xsv
   ```

2. Download the example data (about 150 MB).

   ```sh
   curl -LO https://burntsushi.net/stuff/worldcitiespop.csv
   ```

3. Run the commands from the picture. The sample is random, so you will see
   other cities.

   ```sh
   xsv search -s Population '[0-9]' worldcitiespop.csv \
     | xsv select Country,AccentCity,Population \
     | xsv sample 10 \
     | xsv table
   ```

## Available commands

`xsv <command> --help` explains every option.

**Look at the data**

| Command | What it does |
|---|---|
| `headers` | Show the column names, or the names that many files have in common |
| `count` | Count the rows (instantaneous with an index) |
| `stats` | Show type, range, mean, standard deviation and more for each column |
| `frequency` | Count the most frequent values of each column |
| `table` | Align the columns with [elastic tabstops](https://github.com/BurntSushi/tabwriter) |
| `flatten` | Show one field per line, e.g. `xsv slice -i 5 data.csv \| xsv flatten` |

**Pick rows and columns**

| Command | What it does |
|---|---|
| `search` | Keep rows in which a field matches a regex |
| `select` | Select or re-order columns |
| `slice` | Take rows from any part of the file |
| `sample` | Draw random rows; memory use depends only on the sample size |

**Combine, split and order**

| Command | What it does |
|---|---|
| `join` | Inner, outer and cross joins, using a simple hash index |
| `cat` | Concatenate files by row or by column |
| `split` | Split one file into many files of N rows |
| `partition` | Split one file by the values of a column |
| `sort` | Sort the rows; reads the whole file into memory |
| `reverse` | Reverse the order of the rows; reads the whole file into memory |

**Convert and prepare**

| Command | What it does |
|---|---|
| `index` | Create an index that makes other commands faster |
| `input` | Read CSV data with exotic quoting or escaping rules |
| `fmt` | Change delimiters, record terminators or quoting (also ASCII delimited) |
| `fixlengths` | Pad or truncate records to the same length |

## Make it faster with an index

<!-- md-viz:start:index-speed -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/index-speed-dark.svg">
  <img src="docs/index-speed.svg" width="640" alt="An index makes stats 2 to 7 times faster. Seconds for 1,000,000 rows: xsv stats 1.09 without and 0.15 with an index, xsv stats --everything 1.94 without and 0.93 with it. Creating the index took 0.12 s.">
</picture>
<!-- md-viz:end:index-speed -->

```sh
xsv index worldcitiespop.csv
```

This writes `worldcitiespop.csv.idx` next to the data. `count`, `frequency`,
`sample`, `slice`, `split` and `stats` then use it by themselves. If the CSV
file changes, create the index again: until then, these commands stop with an
error.

With an index, `slice` parses only the rows you ask for, so its time and memory
depend on the size of the slice and not on the size of the file.

## A whirlwind tour

The tour uses the example data from the [first steps](#first-steps), which comes
from the [Data Science Toolkit](https://github.com/petewarden/dstkdata). The
times are from my machine.

### Which columns are there?

```sh
xsv headers worldcitiespop.csv
```

```text
1   Country
2   City
3   AccentCity
4   Region
5   Population
6   Latitude
7   Longitude
```

### What is in each column?

```sh
xsv stats worldcitiespop.csv --everything | xsv table
```

<details>
<summary>Output: type, min, max, mean, median, mode and cardinality of all 7 columns</summary>

```text
field       type     min            max            min_length  max_length  mean          stddev         median     mode         cardinality
Country     Unicode  ad             zw             2           2                                                   cn           234
City        Unicode   bab el ahmar  Þykkvibaer     1           91                                                  san jose     2351892
AccentCity  Unicode   Bâb el Ahmar  ïn Bou Chella  1           91                                                  San Antonio  2375760
Region      Unicode  00             Z9             0           2                                        13         04           397
Population  Integer  7              31480498       0           8           47719.570634  302885.559204  10779                   28754
Latitude    Float    -54.933333     82.483333      1           12          27.188166     21.952614      32.497222  51.15        1038349
Longitude   Float    -179.983333    180            1           14          37.08886      63.22301       35.28      23.8         1167162
```

</details>

This takes about 12 seconds, or about 8 seconds with an index, which itself
takes less than 2 seconds to create. The same type of command in
[another CSV toolkit](https://csvkit.readthedocs.io/) takes about 2 minutes on
the same data.

### What are the last 10 rows?

```sh
xsv count worldcitiespop.csv
xsv slice worldcitiespop.csv -s 3173948 | xsv table
```

`count` prints 3173958, so the slice starts 10 rows before the end. With an
index, both commands are instantaneous.

<details>
<summary>Output: 10 places in Zimbabwe, only one with a population</summary>

```text
Country  City               AccentCity         Region  Population  Latitude     Longitude
zw       zibalonkwe         Zibalonkwe         06                  -19.8333333  27.4666667
zw       zibunkululu        Zibunkululu        06                  -19.6666667  27.6166667
zw       ziga               Ziga               06                  -19.2166667  27.4833333
zw       zikamanas village  Zikamanas Village  00                  -18.2166667  27.95
zw       zimbabwe           Zimbabwe           07                  -20.2666667  30.9166667
zw       zimre park         Zimre Park         04                  -17.8661111  31.2136111
zw       ziyakamanas        Ziyakamanas        00                  -18.2166667  27.95
zw       zizalisari         Zizalisari         04                  -17.7588889  31.0105556
zw       zuzumba            Zuzumba            06                  -20.0333333  27.9333333
zw       zvishavane         Zvishavane         07      79876       -20.3333333  30.0333333
```

</details>

### How many cities have no population count?

```sh
xsv frequency worldcitiespop.csv --limit 5
```

`frequency` counts the values of every column; this took 5 seconds. The line
that answers the question is

```text
Population,(NULL),3125978
```

So most cities have no population count. That is why the pipeline at the top of
this page starts with `xsv search -s Population '[0-9]'`.

<details>
<summary>Output: the 5 most frequent values of all 7 columns</summary>

```text
field,value,count
Country,cn,238985
Country,ru,215938
Country,id,176546
Country,us,141989
Country,ir,123872
City,san jose,328
City,san antonio,320
City,santa rosa,296
City,santa cruz,282
City,san juan,255
AccentCity,San Antonio,317
AccentCity,Santa Rosa,296
AccentCity,Santa Cruz,281
AccentCity,San Juan,254
AccentCity,San Miguel,254
Region,04,159916
Region,02,142158
Region,07,126867
Region,03,122161
Region,05,118441
Population,(NULL),3125978
Population,2310,12
Population,3097,11
Population,983,11
Population,2684,11
Latitude,51.15,777
Latitude,51.083333,772
Latitude,50.933333,769
Latitude,51.116667,769
Latitude,51.133333,767
Longitude,23.8,484
Longitude,23.2,477
Longitude,23.05,476
Longitude,25.3,474
Longitude,23.1,459
```

</details>

### Which country is `at`?

A second file knows the country names. Save a sample of cities and join the two:

```sh
xsv search -s Population '[0-9]' worldcitiespop.csv \
  | xsv select Country,AccentCity,Population \
  | xsv sample 10 > sample.csv
curl -LO https://gist.githubusercontent.com/anonymous/063cb470e56e64e98cf1/raw/98e2589b801f6ca3ff900b01a87fbb7452eb35c7/countrynames.csv
xsv join --no-case Country sample.csv Abbrev countrynames.csv \
  | xsv select 'Country[1],AccentCity,Population' \
  | xsv table
```

The joined data has two columns called `Country`. `Country[1]` selects the second
one, which holds the full name:

```text
Country                                                                              AccentCity       Population
Spain                                                                                Barañáin         22264
Spain                                                                                Puerto Real      36946
Austria                                                                              Moosburg         4602
Hungary                                                                              Hejobaba         1949
Russian Federation | Russia                                                          Polyarnyye Zori  15092
Greece                                                                               Kandíla          1245
Iceland                                                                              Ólafsvík         992
Hungary                                                                              Decs             4210
Bulgaria                                                                             Sliven           94252
Great Britain | UK | England | Scotland | Wales | Northern Ireland | United Kingdom  Leatherhead      43544
```

<details>
<summary>The same join for all 3 million rows takes about 7 seconds</summary>

```sh
xsv join --no-case Abbrev countrynames.csv Country worldcitiespop.csv \
  | xsv select '!Abbrev,Country[1]' \
  > worldcitiespop_countrynames.csv
xsv sample 10 worldcitiespop_countrynames.csv | xsv table
```

`!Abbrev,Country[1]` means: remove the `Abbrev` column and the second `Country`
column. `countrynames.csv` comes first in this join, so the first `Country`
column, which stays, has the full names.

```text
Country                      City                   AccentCity             Region  Population  Latitude    Longitude
Sri Lanka                    miriswatte             Miriswatte             36                  7.2333333   79.9
Romania                      livezile               Livezile               26      1985        44.512222   22.863333
Indonesia                    tawainalu              Tawainalu              22                  -4.0225     121.9273
Russian Federation | Russia  otar                   Otar                   45                  56.975278   48.305278
France                       le breuil-bois robert  le Breuil-Bois Robert  A8                  48.945567   1.717026
France                       lissac                 Lissac                 B1                  45.103094   1.464927
Albania                      lumalasi               Lumalasi               46                  40.6586111  20.7363889
China                        motzushih              Motzushih              11                  27.65       111.966667
Russian Federation | Russia  svakino                Svakino                69                  55.60211    34.559785
Romania                      tirgu pancesti         Tirgu Pancesti         38                  46.216667   27.1
```

</details>

`join` is fast because it builds a very simple hash index of one of the files.
It does an inner join by default and also supports left, right and full outer
joins.

## Installation

| System | Install with |
|---|---|
| Windows, Linux, macOS | [Binaries of the latest release](https://github.com/BurntSushi/xsv/releases/latest) |
| Any system with Rust | `cargo install xsv` |
| macOS with [MacPorts](https://www.macports.org/ports.php?by=name&substr=xsv) | `sudo port install xsv` |
| Nix/NixOS | `nix-env -i xsv` |

Homebrew has [disabled its xsv formula](https://formulae.brew.sh/formula/xsv)
because this repository is archived.

To compile this repository, which probably takes a few minutes:

```sh
git clone https://github.com/BurntSushi/xsv
cd xsv
cargo build --release
```

The binary will end up in `./target/release/xsv`.

## Benchmarks

[BENCHMARKS.md](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/BENCHMARKS.md) has very rough times for 10 of the commands and names the
computer they were measured on.

## Motivation

xsv was made for a 40GB CSV file that was handed to me. I had to figure out the
shape of the data and find a way to integrate it into our existing system, and
every CSV tool I knew was too slow or not flexible enough. Another project had
a few dozen CSV files that should have held the same kind of data, but had
different and unintuitive column names. Indexing, random sampling, searching,
slicing and selecting columns made both manageable. From conversations with
others, CSV files this large don't seem to be a rare event.

Three rules guide the commands:

1. Simple tasks should be easy.
2. Performance trade offs should be exposed in the CLI interface.
3. Composition should not come at the expense of performance.

There are valid criticisms of this project:

1. You shouldn't be working with CSV data because CSV is a terrible format.
2. If your data is gigabytes in size, then CSV is the wrong storage type.
3. Various SQL databases provide all of the operations available in `xsv` with
   more sophisticated indexing support. And the performance is a zillion times
   better.

## Naming collision

This project is unrelated to
[another similar project with the same name](https://mj.ucw.cz/sw/xsv/).

## License

Dual-licensed under [MIT](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/LICENSE-MIT) or the [UNLICENSE](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/UNLICENSE).
