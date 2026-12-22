# xsv

xsv is a command line program for indexing, slicing, analyzing, splitting and
joining CSV files. It began with [a 40GB file](#motivation) for which other CSV
tools were too slow.

> [!WARNING]
> `xsv` is now unmaintained. In lieu of `xsv`, I'd recommend either
> [qsv](https://github.com/dathere/qsv) or [xan](https://github.com/medialab/xan).

Four of the 20 commands, all on the same four cities:

<!-- md-viz:start:commands -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/commands-dark.svg">
  <img src="docs/commands.svg" width="640" alt="Four xsv commands on the same four cities. search keeps the three rows that have a population, frequency counts the rows of each country, partition writes one CSV file for each country, and join adds the country names from a second file">
</picture>
<!-- md-viz:end:commands -->

[Try it](#try-it) · [Available commands](#available-commands) ·
[Installation](#installation) · [Benchmarks](#benchmarks) ·
[A whirlwind tour](#a-whirlwind-tour) · [Motivation](#motivation)

### Try it

1. Download a [binary for Windows, Linux or macOS](https://github.com/BurntSushi/xsv/releases/latest),
   or run `cargo install xsv`. [More ways to install](#installation)

2. Create the two files of the picture. (Without a Unix shell, save the lines
   above each `END` in an editor.)

   ```sh
   cat > cities.csv <<'END'
   code,city,pop
   at,Moosburg,4602
   es,Barañáin,22264
   fr,Les Gravues,
   es,Puerto Real,36946
   END
   cat > countries.csv <<'END'
   code,name
   at,Austria
   es,Spain
   fr,France
   END
   ```

3. Run the four commands of the picture:

   ```sh
   xsv search -s pop '[0-9]' cities.csv
   xsv frequency -s code cities.csv
   xsv partition code out cities.csv
   xsv join code cities.csv code countries.csv
   ```

4. Combine commands with pipes. This lists the cities that have a population,
   the largest first:

   ```console
   $ xsv search -s pop '[0-9]' cities.csv | xsv sort -s pop -NR | xsv select city,pop | xsv table
   city         pop
   Puerto Real  36946
   Barañáin     22264
   Moosburg     4602
   ```

### Available commands

Each command links to its source file, which starts with the full help text.
`xsv <command> --help` prints the same.

| You want to | You use |
|---|---|
| **Look at a file** | |
| show the headers, or those that many files share | [`headers`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/headers.rs) |
| count the rows (instantaneous with an index) | [`count`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/count.rs) |
| see type, min, max, mean and standard deviation of each column; `--everything` adds median, mode and cardinality | [`stats`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/stats.rs) |
| see the most frequent values of each column (parallel with an index) | [`frequency`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/frequency.rs) |
| print aligned columns with [elastic tabstops](https://github.com/BurntSushi/tabwriter) | [`table`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/table.rs) |
| view one record at a time, e.g. `xsv slice -i 5 data.csv \| xsv flatten` | [`flatten`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/flatten.rs) |
| **Choose rows and columns** | |
| keep the rows in which a field matches a regex | [`search`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/search.rs) |
| take a range of rows (with an index, only these are parsed) | [`slice`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/slice.rs) |
| draw random rows, with memory proportional to the sample (reservoir sampling) | [`sample`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/sample.rs) |
| select or re-order columns | [`select`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/select.rs) |
| **Order, combine and split** | |
| sort the rows (reads the whole file into memory) | [`sort`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/sort.rs) |
| reverse the order of the rows | [`reverse`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/reverse.rs) |
| join two files: inner, outer or cross, with a simple hash index | [`join`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/join.rs) |
| concatenate files by row or by column | [`cat`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/cat.rs) |
| write one file for each value of a column | [`partition`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/partition.rs) |
| write chunks of N rows | [`split`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/split.rs) |
| **Repair and convert** | |
| change delimiters, record terminators or quoting (also ASCII delimited data) | [`fmt`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/fmt.rs) |
| read exotic quoting and escaping | [`input`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/input.rs) |
| pad or truncate records to the same length | [`fixlengths`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/fixlengths.rs) |
| **Make the others faster** | |
| create an index: very quick, gives constant time access to any row | [`index`](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/src/cmd/index.rs) |

### Installation

| You have | You run |
|---|---|
| Windows, Linux or macOS | Download a [binary from GitHub](https://github.com/BurntSushi/xsv/releases/latest) |
| [Cargo](https://crates.io/install), the package manager of [Rust](https://www.rust-lang.org/) | `cargo install xsv` ([crates.io](https://crates.io/crates/xsv)) |
| macOS with [MacPorts](https://www.macports.org/ports.php?by=name&substr=xsv) | `sudo port install xsv` |
| Nix/NixOS | `nix-env -i xsv` |
| macOS with Homebrew | `brew install xsv` no longer works: Homebrew [disabled the formula](https://formulae.brew.sh/formula/xsv) on 2026-04-27 |

To compile this repository, which will probably take a few minutes:

```sh
git clone https://github.com/BurntSushi/xsv
cd xsv
cargo build --release
```

The binary will end up in `./target/release/xsv`.

### Benchmarks

Run `xsv index data.csv` once, and the commands that can use the index find it by
themselves. If the file changes, create the index again: the old one leads to an
error.

<!-- md-viz:start:index-speed -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/index-speed-dark.svg">
  <img src="docs/index-speed.svg" width="640" alt="With an index, the same commands finish sooner. stats --everything: without index 1.94 s, with index 0.93 s; stats: without index 1.09 s, with index 0.15 s; slice, 1 row from the middle: without index 0.08 s, with index 0.01 s">
</picture>
<!-- md-viz:end:index-speed -->

These are [very rough benchmarks](https://github.com/BurntSushi/xsv/blob/f4304660231d7907798e831411871d2679d335c3/BENCHMARKS.md), measured on an Intel i7-6900K
with 64GB of memory. The linked page has the times of the other commands.

### A whirlwind tour

The tour examines a file with 3,173,958 cities:
[overview](#get-an-overview) · [index](#make-it-faster-with-an-index) ·
[choose rows and columns](#choose-rows-and-columns) · [join](#join-a-second-file)

#### Get an overview

Let's say you're playing with some of the data from the
[Data Science Toolkit](https://github.com/petewarden/dstkdata), which contains
several CSV files. Maybe you're interested in the population counts of each
city in the world. So grab the data and start examining it:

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

The next thing you might want to do is get an overview of the kind of data that
appears in each column. The `stats` command will do this for you:

```console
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

The code in this repository also prints a column `sum` after `type`.

The `xsv table` command takes any CSV data and formats it into aligned columns
using [elastic tabstops](https://github.com/BurntSushi/tabwriter). You'll
notice that it even gets alignment right with respect to Unicode characters.

#### Make it faster with an index

So, this command takes about 12 seconds to run on my machine, but we can speed
it up by creating an index and re-running the command:

```console
$ xsv index worldcitiespop.csv
$ xsv stats worldcitiespop.csv --everything | xsv table
...
```

Which cuts it down to about 8 seconds on my machine. (And creating the index
takes less than 2 seconds.)

Notably, the same type of "statistics" command in another
[CSV command line toolkit](https://csvkit.readthedocs.io/)
takes about 2 minutes to produce similar statistics on the same data set.

Creating an index gives us more than just faster statistics gathering. It also
makes slice operations extremely fast because *only the sliced portion* has to
be parsed. For example, let's say you wanted to grab the last 10 records:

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

These commands are *instantaneous* because they run in time and memory
proportional to the size of the slice (which means they will scale to
arbitrarily large CSV data).

#### Choose rows and columns

You might not always want to see every column in
the CSV data. In this case, maybe we only care about the country, city and
population. So let's take a look at 10 random rows:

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
that? `frequency` counts the values of each column, in only 5 seconds:

```console
$ xsv frequency worldcitiespop.csv --limit 5
field,value,count
...
Population,(NULL),3125978
Population,2310,12
Population,3097,11
Population,983,11
Population,2684,11
...
```

<details>
<summary>The whole output: the 5 most frequent values of all 7 columns</summary>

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

So it seems that most cities do not have a population count associated with
them at all. No matter—we can adjust our previous command so that it only
shows rows with a population count:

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

#### Join a second file

Erk. Which country is `at`? No clue, but the Data Science Toolkit has a CSV
file called `countrynames.csv`. Let's grab it and do a join so we can see which
countries these are. (`sample.csv` holds the 10 rows above.)

```console
$ curl -LO https://gist.githubusercontent.com/anonymous/063cb470e56e64e98cf1/raw/98e2589b801f6ca3ff900b01a87fbb7452eb35c7/countrynames.csv
$ xsv headers countrynames.csv
1   Abbrev
2   Country
$ xsv join --no-case  Country sample.csv Abbrev countrynames.csv | xsv table
Country  AccentCity       Population  Abbrev  Country
es       Barañáin         22264       ES      Spain
es       Puerto Real      36946       ES      Spain
at       Moosburg         4602        AT      Austria
...
```

Whoops, now we have two columns called `Country` and an `Abbrev` column that we
no longer need. This is easy to fix by re-ordering columns with the `xsv
select` command:

```console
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

Perhaps we can do this with the original CSV data? Indeed we can—because
joins in `xsv` are fast.

```console
$ xsv join --no-case Abbrev countrynames.csv Country worldcitiespop.csv \
  | xsv select '!Abbrev,Country[1]' \
  > worldcitiespop_countrynames.csv
```

<details>
<summary>10 random rows of the result, now with full country names</summary>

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

The `!Abbrev,Country[1]` syntax means, "remove the `Abbrev` column and remove
the second occurrence of the `Country` column." Since we joined with
`countrynames.csv` first, the first `Country` name (fully expanded) is now
included in the CSV data.

This `xsv join` command takes about 7 seconds on my machine. The performance
comes from constructing a very simple hash index of one of the CSV data files
given. The `join` command does an inner join by default, but it also has left,
right and full outer join support too.

### Goals

Commands should be simple, fast and composable:

1. Simple tasks should be easy.
2. Performance trade offs should be exposed in the CLI interface.
3. Composition should not come at the expense of performance.

### Motivation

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

Dual-licensed under MIT or the [UNLICENSE](https://unlicense.org).
