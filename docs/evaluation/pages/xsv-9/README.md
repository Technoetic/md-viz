# xsv

`xsv` is a command line program for indexing, slicing, analyzing, splitting
and joining CSV files. It began with a 40GB file for which other tools were too
slow. Each command does one job, and you combine them with pipes.

> [!WARNING]
> **`xsv` is now unmaintained.** In lieu of `xsv`, I'd recommend either
> [qsv](https://github.com/dathere/qsv) or
> [xan](https://github.com/medialab/xan).

Here three commands find the largest cities in a small table:

<!-- md-viz:start:pipeline -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pipeline-dark.svg">
  <img src="docs/pipeline.svg" width="640" alt="Three xsv commands turn a table of five cities into a sorted list of three. search leaves out the two rows without a population, select leaves out the column Country, and sort puts the largest city first: Sliven 94252, Lüdenscheid 80045, Moosburg 4602">
</picture>
<!-- md-viz:end:pipeline -->

[Commands](#available-commands) ·
[Index](#speed-up-with-an-index) ·
[Installation](#installation) ·
[Tour](#a-whirlwind-tour) ·
[Benchmarks](#benchmarks) ·
[Motivation](#motivation)

### Try it

1. [Download a binary](https://github.com/BurntSushi/xsv/releases/latest) for
   Windows, Linux or macOS, or run `cargo install xsv`.
   ([Other ways](#installation))
2. Save this as `cities.csv`:

   ```csv
   Country,City,Population
   at,Moosburg,4602
   us,Appleton,
   bg,Sliven,94252
   za,Klipdrift,
   de,Lüdenscheid,80045
   ```

3. Run the three commands from the picture. `xsv table` only aligns the output:

   ```bash
   $ xsv search -s Population '[0-9]' cities.csv \
     | xsv select City,Population \
     | xsv sort -s Population --numeric --reverse \
     | xsv table
   City         Population
   Sliven       94252
   Lüdenscheid  80045
   Moosburg     4602
   ```


### Available commands

Each name links to the source file, which starts with the help text and all
options. `xsv <command> --help` prints the same text.

| You want to | You use |
|---|---|
| **Look at the data** | |
| Show the column names, or the names of many files | [`headers`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/headers.rs) |
| Count the rows | [`count`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/count.rs) ⚡ |
| Show aligned columns, using [elastic tabstops](https://github.com/BurntSushi/tabwriter) | [`table`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/table.rs) |
| Read one record at a time, one field per line | [`flatten`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/flatten.rs) |
| Get type, mean, median, range and more of each column | [`stats`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/stats.rs) ⚡ |
| Count how often each value occurs in each column | [`frequency`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/frequency.rs) ⚡ |
| **Take a part of it** | |
| Keep the rows in which a field matches a regex | [`search`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/search.rs) |
| Pick, drop or re-order columns | [`select`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/select.rs) |
| Take rows from any part of the file | [`slice`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/slice.rs) ⚡ |
| Draw random rows, with memory proportional to the sample (reservoir sampling) | [`sample`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/sample.rs) ⚡ |
| **Order, combine, divide** | |
| Sort the rows | [`sort`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/sort.rs) |
| Reverse the rows | [`reverse`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/reverse.rs) |
| Join two files: inner, outer or cross | [`join`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/join.rs) |
| Put files together by row or by column | [`cat`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/cat.rs) |
| Write one file for each value of a column | [`partition`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/partition.rs) |
| Write files of N rows each | [`split`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/split.rs) ⚡ |
| **Change the format** | |
| Read exotic quoting and escaping | [`input`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/input.rs) |
| Write other delimiters, record terminators or quoting, also ASCII delimited data | [`fmt`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/fmt.rs) |
| Pad or truncate records to the same length | [`fixlengths`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/fixlengths.rs) |
| **Make it faster** | |
| Create an index for the commands with ⚡ | [`index`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/index.rs) |


### Speed up with an index

Run `index` once for a file. The commands marked ⚡ then use the index by
themselves, and a slice only parses the rows that it returns:

```bash
$ xsv index data.csv
$ xsv stats data.csv --everything | xsv table
```

<!-- md-viz:start:index-speed -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/index-speed-dark.svg">
  <img src="docs/index-speed.svg" width="640" alt="An index cuts the time by half or more. stats --everything: without index 1.94 s, with index 0.93 s; stats: without index 1.09 s, with index 0.15 s; slice -i 500000: without index 0.08 s, with index 0.01 s">
</picture>
<!-- md-viz:end:index-speed -->

The index is the file `data.csv.idx`. If you change the CSV file later,
run `index` again; until then the commands that use the index stop with an error.


### Installation

| You have | You run |
|---|---|
| Windows, Linux or macOS | [Download a binary from Github](https://github.com/BurntSushi/xsv/releases/latest) |
| [Cargo](https://crates.io/install), [Rust's](https://www.rust-lang.org/) package manager | `cargo install xsv` (from [crates.io](https://crates.io/crates/xsv)) |
| [MacPorts](https://www.macports.org/ports.php?by=name&substr=xsv) | `sudo port install xsv` |
| Nix/NixOS | `nix-env -i xsv` |
| Homebrew | `brew install xsv` worked until Homebrew [disabled the formula](https://formulae.brew.sh/formula/xsv) on 2026-04-27 |

To compile from this repository, which will probably take a few minutes:

```bash
git clone https://github.com/BurntSushi/xsv
cd xsv
cargo build --release
```

The binary will end up in `./target/release/xsv`.


### A whirlwind tour

Let's say you're playing with some of the data from the
[Data Science Toolkit](https://github.com/petewarden/dstkdata), which contains
several CSV files. Maybe you're interested in the population counts of each
city in the world.

#### Get an overview

```bash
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

`stats` shows what kind of data appears in each column:

```bash
$ xsv stats worldcitiespop.csv --everything | xsv table
field       type     min            max            min_length  max_length  mean          stddev         median     mode         cardinality
Country     Unicode  ad             zw             2           2                                                   cn           234
City        Unicode   bab el ahmar  Þykkvibaer     1           91                                                  san jose     2351892
AccentCity  Unicode   Bâb el Ahmar  ïn Bou Chella  1           91                                                  San Antonio  2375760
Region      Unicode  00             Z9             0           2                                        13         04           397
Population  Integer  7              31480498       0           8           47719.570634  302885.559204  10779                   28754
Latitude    Float    -54.933333     82.483333      1           12          27.188166     21.952614      32.497222  51.15        1038349
Longitude   Float    -179.983333    180            1           14          37.08886      63.22301       35.28      23.8         1167162
```

The output is from an earlier version; 0.13.0 also prints a column `sum` after
`type`. `xsv table` gets the alignment right with Unicode characters, too.

This takes about 12 seconds on my machine, and about 8 seconds
[with an index](#speed-up-with-an-index), which takes less than 2 seconds to
create. The same type of command in another
[CSV command line toolkit](https://csvkit.readthedocs.io/) takes about 2 minutes
on the same data set.

#### Slice

With the index, grabbing the last 10 records is *instantaneous*. Time and memory
are proportional to the size of the slice, however large the file is:

```bash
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

#### Pick columns and random rows

Maybe we only care about the country, city and population. Let's take a look at
10 random rows:

```bash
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
that? `xsv frequency` counts the values of each column, here in 5 seconds:

```bash
$ xsv frequency worldcitiespop.csv --limit 5
```

<details>
<summary>Output: 3125978 of the 3173958 rows have no population, shown as <code>(NULL)</code></summary>

```csv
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

#### Filter

So let's only show rows with a population count:

```bash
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

#### Join

Erk. Which country is `at`? No clue, but the Data Science Toolkit has a CSV
file called `countrynames.csv`. Save the ten rows above as `sample.csv` (without
`xsv table`), then join the two files:

```bash
$ curl -LO https://gist.githubusercontent.com/anonymous/063cb470e56e64e98cf1/raw/98e2589b801f6ca3ff900b01a87fbb7452eb35c7/countrynames.csv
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

Now we have two columns called `Country` and an `Abbrev` column that we no longer
need. `xsv select` fixes that:

```bash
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
<summary>The same join with the original data, all 3173958 rows, takes about 7 seconds</summary>

```bash
$ xsv join --no-case Abbrev countrynames.csv Country worldcitiespop.csv \
  | xsv select '!Abbrev,Country[1]' \
  > worldcitiespop_countrynames.csv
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

The `!Abbrev,Country[1]` syntax means, "remove the `Abbrev` column and remove
the second occurrence of the `Country` column." Since we joined with
`countrynames.csv` first, the first `Country` name (fully expanded) is now
included in the CSV data.

</details>

Joins are fast because `xsv` constructs a very simple hash index of one of the
files. The default is an inner join; left, right and full outer joins are
supported, too.


### Benchmarks

The chart [above](#speed-up-with-an-index) shows three of the [very rough
benchmarks](https://github.com/BurntSushi/xsv/blob/master/BENCHMARKS.md) that
I've compiled of various `xsv` commands.


### Motivation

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


### Naming collision

This project is unrelated to another similar project with the same name:
https://mj.ucw.cz/sw/xsv/


### License

Dual-licensed under [MIT](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/LICENSE-MIT) or the [UNLICENSE](https://unlicense.org).
