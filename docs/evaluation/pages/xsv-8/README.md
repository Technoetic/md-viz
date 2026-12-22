# xsv

> [!WARNING]
> **`xsv` is now unmaintained.** In lieu of `xsv`, I'd recommend either
> [qsv](https://github.com/dathere/qsv) or [xan](https://github.com/medialab/xan).

xsv is a command line program for indexing, slicing, analyzing, splitting
and joining CSV files. It began with a 40GB file that other CSV tools were too
slow for. Each command does one thing, and a pipe combines them:

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/idea-dark.svg">
  <img src="docs/idea.svg" width="640" alt="Four xsv commands in one pipe turn cities.csv into a short sorted table. cities.csv has five cities. search keeps the three with a population, select drops the Country column, sort puts the largest first and table aligns the columns: Lüdenscheid 80045, Puerto Real 36946, Moosburg 4602">
</picture>
<!-- md-viz:end:idea -->

[First steps](#first-steps) · [Commands](#available-commands) · [Benchmarks](#benchmarks) · [Tour with 3 million rows](#a-whirlwind-tour) · [Installation](#installation) · [Motivation](#motivation)

## First steps

1. Get `xsv`: download a [binary for Windows, Linux or macOS](https://github.com/BurntSushi/xsv/releases/latest),
   or run `cargo install xsv`. [Other ways](#installation)
2. Save these lines as `cities.csv`:

   ```csv
   Country,City,Population
   cn,Guankoushang,
   de,Lüdenscheid,80045
   at,Moosburg,4602
   us,Appleton,
   es,Puerto Real,36946
   ```

3. Run the four commands from the picture:

   ```sh
   xsv search -s Population '[0-9]' cities.csv \
     | xsv select City,Population \
     | xsv sort -N -R -s Population \
     | xsv table
   ```

4. For a large file, run `xsv index data.csv` once. Commands that can use the
   index then [find it themselves](#benchmarks).

## Available commands

`xsv <command> --help` shows all options. The links lead to the source files,
which contain the same text.

| You want | You use |
|---|---|
| **Look at a file** |  |
| Show the column names, or the ones that many files share | [`headers`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/headers.rs) |
| Count the rows (instantaneous with an index) | [`count`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/count.rs) |
| Show type, range, mean and standard deviation of each column, with `--everything` also median, mode and cardinality | [`stats`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/stats.rs) |
| Count how often each value occurs in each column | [`frequency`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/frequency.rs) |
| Print aligned columns with [elastic tabstops](https://github.com/BurntSushi/tabwriter) | [`table`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/table.rs) |
| Read one record at a time, one field per line | [`flatten`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/flatten.rs) |
| **Take a part of it** |  |
| Keep the rows where a field matches a regex | [`search`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/search.rs) |
| Keep, drop or re-order columns | [`select`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/select.rs) |
| Take rows from any position (with an index, only those rows are parsed) | [`slice`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/slice.rs) |
| Draw random rows, with memory only for the sample | [`sample`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/sample.rs) |
| **Change the order** |  |
| Sort the rows | [`sort`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/sort.rs) |
| Reverse the rows | [`reverse`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/reverse.rs) |
| **Combine and divide files** |  |
| Join two files on a column: inner, left, right, full or cross | [`join`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/join.rs) |
| Put files below or beside each other | [`cat`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/cat.rs) |
| Write chunks of N rows to separate files | [`split`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/split.rs) |
| Write one file for each value of a column | [`partition`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/partition.rs) |
| **Repair and convert** |  |
| Give all records the same length by padding or truncating | [`fixlengths`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/fixlengths.rs) |
| Read exotic quoting and escaping rules | [`input`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/input.rs) |
| Write other delimiters, record terminators or quoting, also ASCII delimited | [`fmt`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/fmt.rs) |
| **Make the rest faster** |  |
| Create an index with constant time access to the rows | [`index`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/index.rs) |

`sort`, `reverse`, `table` and `stats --everything` read all of the data into
memory. For a file that does not fit, cut it down first with `slice`, `sample`,
`search` or `select`.

## Benchmarks

An index is created once per file, next to it as `data.csv.idx`. When the CSV
file changes, commands that use the index stop with an error until you run
`xsv index` again.

<!-- md-viz:start:index-speed -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/index-speed-dark.svg">
  <img src="docs/index-speed.svg" width="640" alt="With an index, the same commands take less than half the time. stats: without index 1.09 s, with index 0.15 s; stats --everything: without index 1.94 s, with index 0.93 s; slice, one row from the middle: without index 0.08 s, with index 0.01 s">
</picture>
<!-- md-viz:end:index-speed -->

All values are in the [very rough benchmarks](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/BENCHMARKS.md).

With the 3,173,958 rows of the tour below, `xsv stats --everything` takes about
12 seconds on my machine, and about 8 seconds with an index that takes less than
2 seconds to create. The same type of command in another
[CSV command line toolkit](https://csvkit.readthedocs.io/) takes about 2 minutes.

## A whirlwind tour

Let's say you're playing with some of the data from the
[Data Science Toolkit](https://github.com/petewarden/dstkdata), which contains
several CSV files. Maybe you're interested in the population counts of each
city in the world.

### See what is in the file

```console
$ curl -LO https://burntsushi.net/stuff/worldcitiespop.csv
$ xsv headers worldcitiespop.csv
1   Country
2   City
3   AccentCity
4   Region
5   Population
6   Latitude
7   Longitude
```

`stats` gives an overview of the kind of data in each column, and `table` aligns
it, even with Unicode characters:

```sh
xsv index worldcitiespop.csv
xsv stats worldcitiespop.csv --everything | xsv table
```

<details>
<summary>Output: 7 columns, from 234 countries to 2,375,760 different city names</summary>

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

Version 0.13.0 also prints a column `sum` after `type`.

</details>

### Take the last 10 rows

With an index, *only the sliced portion* has to be parsed. These commands are
*instantaneous*, however large the file is:

```console
$ xsv count worldcitiespop.csv
3173958
$ xsv slice worldcitiespop.csv -s 3173948 | xsv table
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

### Pick 10 random rows

Maybe we only care about the country, city and population:

```console
$ xsv select Country,AccentCity,Population worldcitiespop.csv \
  | xsv sample 10 \
  | xsv table
Country  AccentCity       Population
cn       Guankoushang
za       Klipdrift
ma       Ouled Hammou
fr       Les Gravues
la       Ban Phadèng
de       Lüdenscheid      80045
qa       Umm ash Shubrum
bd       Panditgoan
us       Appleton
ua       Lukashenkivske
```

Whoops! It seems some cities don't have population counts. How pervasive is
that? `frequency` counts the values of each column, here in 5 seconds:

```sh
xsv frequency worldcitiespop.csv --limit 5
```

<details>
<summary>Output: 3,125,978 rows have no population</summary>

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

So most cities do not have a population count. No matter, we can keep only the
rows that have one:

```console
$ xsv search -s Population '[0-9]' worldcitiespop.csv \
  | xsv select Country,AccentCity,Population \
  | xsv sample 10 \
  | xsv table
Country  AccentCity       Population
es       Barañáin         22264
es       Puerto Real      36946
at       Moosburg         4602
hu       Hejobaba         1949
ru       Polyarnyye Zori  15092
gr       Kandíla          1245
is       Ólafsvík         992
hu       Decs             4210
bg       Sliven           94252
gb       Leatherhead      43544
```

### Add the country names

Which country is `at`? The Data Science Toolkit has a CSV file called
`countrynames.csv`. With the ten rows above saved as `sample.csv`, `join` looks up
the names, and `select` keeps the second column called `Country` (`Country[1]`):

```console
$ curl -LO https://gist.githubusercontent.com/anonymous/063cb470e56e64e98cf1/raw/98e2589b801f6ca3ff900b01a87fbb7452eb35c7/countrynames.csv
$ xsv join --no-case  Country sample.csv Abbrev countrynames.csv \
  | xsv select 'Country[1],AccentCity,Population' \
  | xsv table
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
<summary>The same join before <code>select</code>, with all five columns</summary>

```console
$ xsv headers countrynames.csv
1   Abbrev
2   Country
$ xsv join --no-case  Country sample.csv Abbrev countrynames.csv | xsv table
Country  AccentCity       Population  Abbrev  Country
es       Barañáin         22264       ES      Spain
es       Puerto Real      36946       ES      Spain
at       Moosburg         4602        AT      Austria
hu       Hejobaba         1949        HU      Hungary
ru       Polyarnyye Zori  15092       RU      Russian Federation | Russia
gr       Kandíla          1245        GR      Greece
is       Ólafsvík         992         IS      Iceland
hu       Decs             4210        HU      Hungary
bg       Sliven           94252       BG      Bulgaria
gb       Leatherhead      43544       GB      Great Britain | UK | England | Scotland | Wales | Northern Ireland | United Kingdom
```

</details>

Joins in `xsv` are fast, so we can do this with the original CSV data. It takes
about 7 seconds on my machine:

```sh
xsv join --no-case Abbrev countrynames.csv Country worldcitiespop.csv \
  | xsv select '!Abbrev,Country[1]' \
  > worldcitiespop_countrynames.csv
```

`!Abbrev,Country[1]` means "remove the `Abbrev` column and the second `Country`
column". `countrynames.csv` came first, so the full name is the one that stays.

<details>
<summary>10 random rows of the result</summary>

```console
$ xsv sample 10 worldcitiespop_countrynames.csv | xsv table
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

The performance comes from a very simple hash index of one of the CSV files.
`join` does an inner join by default, and also left, right and full outer joins.

## Installation

| You have | You run |
|---|---|
| Windows, Linux or macOS | Nothing to build: [binaries from GitHub](https://github.com/BurntSushi/xsv/releases/latest) |
| [Cargo](https://crates.io/install), [Rust's](https://www.rust-lang.org/) package manager | `cargo install xsv` ([crates.io](https://crates.io/crates/xsv)) |
| [MacPorts](https://www.macports.org/ports.php?by=name&substr=xsv) | `sudo port install xsv` |
| Nix/NixOS | `nix-env -i xsv` |

Homebrew has [disabled its `xsv` formula](https://formulae.brew.sh/formula/xsv)
because this repository is archived, so `brew install xsv` no longer works.

To compile from this repository, which takes a few minutes:

```sh
git clone https://github.com/BurntSushi/xsv
cd xsv
cargo build --release
```

The binary will end up in `./target/release/xsv`.

## Motivation

Commands should be simple, fast and composable:

1. Simple tasks should be easy.
2. Performance trade offs should be exposed in the CLI interface.
3. Composition should not come at the expense of performance.

Here are several valid criticisms of this project:

1. You shouldn't be working with CSV data because CSV is a terrible format.
2. If your data is gigabytes in size, then CSV is the wrong storage type.
3. Various SQL databases provide all of the operations available in `xsv` with
   more sophisticated indexing support. And the performance is a zillion times
   better.

I'm sure there are more criticisms, but the impetus for this project was a 40GB
CSV file that was handed to me. I was tasked with figuring out the shape of the
data inside of it and coming up with a way to integrate it into our existing
system. It was then that I realized that every single CSV tool I knew about was
woefully inadequate. They were just too slow or didn't provide enough
flexibility. (Another project I had comprised of a few dozen CSV files. They
were smaller than 40GB, but they were each supposed to represent the same kind
of data. But they all had different column and unintuitive column names. Useful
CSV inspection tools were critical here—and they had to be reasonably fast.)

The key ingredients for helping me with my task were indexing, random sampling,
searching, slicing and selecting columns. All of these things made dealing with
40GB of CSV data a bit more manageable (or dozens of CSV files).

Getting handed a large CSV file *once* was enough to launch me on this quest.
From conversations I've had with others, CSV data files this large don't seem
to be a rare event. Therefore, I believe there is room for a tool that has a
hope of dealing with data that large.

## Naming collision

This project is unrelated to another similar project with the same name:
https://mj.ucw.cz/sw/xsv/

## License

Dual-licensed under [MIT](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/LICENSE-MIT) or the [UNLICENSE](https://unlicense.org).
