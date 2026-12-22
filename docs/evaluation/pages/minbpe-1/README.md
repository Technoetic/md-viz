# minbpe

Minimal, clean code for the (byte-level) Byte Pair Encoding (BPE) algorithm commonly used in LLM tokenization. Train your own tokenizer on a text, turn text into tokens and back, or reproduce the tokens of GPT-4, in a few short Python files that are meant to be read.

BPE starts with the bytes of a text and gives the most frequent pair of neighbours a new token, again and again. Here `aaabdaaabac` shrinks from 11 tokens to 5:

<!-- md-viz:start:merges -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/bpe-merges-dark.svg">
  <img src="assets/bpe-merges.svg" width="640" alt="Three merges turn the 11 bytes of aaabdaaabac into 5 tokens. The most frequent pair of neighbours becomes a new token: 97 + 97 becomes 256 (aa), 256 + 97 becomes 257 (aaa), 257 + 98 becomes 258 (aaab). The result is 258, 100, 258, 97, 99">
</picture>
<!-- md-viz:end:merges -->

[quick start](#quick-start) · [which tokenizer](#which-tokenizer) · [GPT-4 comparison](#inference-gpt-4-comparison) · [training](#training) · [tests](#tests) · [exercise](#exercise) · [lecture](#lecture)

## quick start

1. Get the code. There is no package to install, so run Python inside this folder:

   ```sh
   git clone https://github.com/karpathy/minbpe.git
   cd minbpe
   ```

2. Install `regex` and `tiktoken`, which `import minbpe` needs:

   ```sh
   pip install -r requirements.txt
   ```

3. Reproduce the picture:

   ```python
   from minbpe import BasicTokenizer
   tokenizer = BasicTokenizer()
   text = "aaabdaaabac"
   tokenizer.train(text, 256 + 3) # 256 are the byte tokens, then do 3 merges
   print(tokenizer.encode(text))
   # [258, 100, 258, 97, 99]
   print(tokenizer.decode([258, 100, 258, 97, 99]))
   # aaabdaaabac
   tokenizer.save("toy")
   # writes two files: toy.model (for loading) and toy.vocab (for viewing)
   ```

<details>
<summary>Why these ids differ from the letters in the Wikipedia example</summary>

The text comes from the [Wikipedia article on BPE](https://en.wikipedia.org/wiki/Byte_pair_encoding). There, 3 merges result in the string `XdXac`, where X=ZY, Y=ab, and Z=aa.

- minbpe always allocates the 256 individual bytes as tokens first. So a=97, b=98, c=99, d=100 (their [ASCII](https://www.asciitable.com) values), and the first merge gets the id 256.
- After the first merge, `256 97` and `97 98` are equally frequent. minbpe takes the pair that it saw first, so its 257 is `aaa`, where Wikipedia's Y is `ab`.
- The third merge gives `aaab` in both cases: `XdXac` is `[258, 100, 258, 97, 99]`.

</details>

## which tokenizer

All three encode text to tokens and decode tokens to text.

| You want | You use |
|---|---|
| The simplest BPE, directly on the text | `BasicTokenizer` ([basic.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/basic.py)), see [training](#training) |
| The approach of GPT-2 and GPT-4: split the text first, handle special tokens | `RegexTokenizer` ([regex.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/regex.py)), see [training](#training) |
| Exactly the tokens of GPT-4, without training | `GPT4Tokenizer` ([gpt4.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/gpt4.py)), see [GPT-4 comparison](#inference-gpt-4-comparison) |

`RegexTokenizer` splits the text by category (think: letters, numbers, punctuation) before it merges, so no token crosses a border between two pieces. This is `in 2020, on` after both were trained by [train.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/train.py):

<!-- md-viz:start:split -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/basic-and-regex-dark.svg">
  <img src="assets/basic-and-regex.svg" width="640" alt="The text &#x27;in 2020, on&#x27; as tokens. BasicTokenizer has 5 tokens, and three of them cross a border: &#x27;in&#x27; with its space, &#x27;20&#x27;, and the comma with its space. RegexTokenizer has 6 tokens, and none crosses a border.">
</picture>
<!-- md-viz:end:split -->

The rest of the code:

| File | What it does |
|---|---|
| [minbpe/base.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/base.py) | The base class `Tokenizer` with save/load and a few helper functions. Inherit from it, don't use it directly |
| [train.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/train.py) | Trains the first two tokenizers on [tests/taylorswift.txt](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/tests/taylorswift.txt) (the Wikipedia entry for her kek) and saves the vocab to `models/`. Runs in about 25 seconds on my (M1) MacBook |

All of the files are very short and thoroughly commented. I tried hard to keep the code clean, readable and hackable, so don't be scared to read it.

## inference: GPT-4 comparison

`GPT4Tokenizer` gives the same tokens as [tiktoken](https://github.com/openai/tiktoken), the library of OpenAI:

```python
text = "hello123!!!? (안녕하세요!) 😉"

# tiktoken
import tiktoken
enc = tiktoken.get_encoding("cl100k_base")
print(enc.encode(text))
# [15339, 4513, 12340, 30, 320, 31495, 230, 75265, 243, 92245, 16715, 57037]

# ours
from minbpe import GPT4Tokenizer
tokenizer = GPT4Tokenizer()
print(tokenizer.encode(text))
# [15339, 4513, 12340, 30, 320, 31495, 230, 75265, 243, 92245, 16715, 57037]
```

It is a light wrapper around `RegexTokenizer` that passes in the merges and the special tokens of GPT-4. It also handles some unfortunate (and likely historical?) 1-byte token permutations. It cannot be trained, saved or loaded.

Special tokens match too, when you allow them:

```python
text = "<|endoftext|>hello world"
print(enc.encode(text, allowed_special="all"))       # tiktoken
# [100257, 15339, 1917]
print(tokenizer.encode(text, allowed_special="all")) # ours
# [100257, 15339, 1917]
```

> [!WARNING]
> Allow special tokens only in text that you trust. Otherwise this can become a major footgun, unintentionally tokenizing attacker-controlled data (e.g. user prompts) with special tokens.

| `allowed_special` | A registered special token in the text |
|---|---|
| `"none_raise"` (default) | raises an error |
| `"none"` | is encoded like ordinary text |
| `"all"` | becomes its special id |
| a set, e.g. `{"<\|endoftext\|>"}` | becomes its special id if it is in the set, otherwise ordinary text |

## training

Unlike tiktoken, this code allows you to train your own tokenizer. `BasicTokenizer` and `RegexTokenizer` are trained, saved and loaded in the same way. Take the basic one if you don't want the complexity of regex patterns and don't care for special tokens.

```python
from minbpe import RegexTokenizer # or BasicTokenizer
tokenizer = RegexTokenizer() # splits with the GPT-4 pattern by default
tokenizer.train(very_long_training_string, vocab_size=32768)
tokenizer.encode("hello world") # string -> tokens
tokenizer.decode([1000, 2000, 3000]) # tokens -> string
tokenizer.save("tok32k") # writes tok32k.model and tok32k.vocab
tokenizer.load("tok32k.model") # loads the model back, the vocab is just for vis
```

Change the vocabulary size depending on the size of your dataset. In principle and to my knowledge, if you train the `RegexTokenizer` on a large dataset with a vocabulary size of 100K, you would reproduce the GPT-4 tokenizer.

**Special tokens** (only `RegexTokenizer`) come right after the last merge, so with `vocab_size=32768` the first one gets the id 32768:

| Ids | Tokens |
|---|---|
| 0 to 255 | raw bytes |
| 256 to 32767 | merges |
| 32768 and up | your special tokens |

```python
tokenizer.register_special_tokens({"<|endoftext|>": 32768})
tokenizer.encode("<|endoftext|>hello world", allowed_special="all")
```

## tests

The tests in [tests/](https://github.com/karpathy/minbpe/tree/1acefe89412b20245db5a22d2a02001e547dc602/tests/) are also a nice place to look for more usage examples. They use pytest:

```sh
pip install pytest
pytest -v .
```

## community extensions

* [gnp/minbpe-rs](https://github.com/gnp/minbpe-rs): A Rust implementation of `minbpe` providing (near) one-to-one correspondence with the Python version

## exercise

For those trying to study BPE, [exercise.md](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/exercise.md) shows how to build your own minbpe step by step.

## lecture

I built the code in this repository in this [YouTube video](https://www.youtube.com/watch?v=zduSFxRajkE). You can also find this lecture in text form in [lecture.md](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/lecture.md).

<details>
<summary>Where BPE comes from: Sennrich et al. 2015 and GPT-2</summary>

The algorithm is "byte-level" because it runs on UTF-8 encoded strings. It was popularized for LLMs by the [GPT-2 paper](https://d4mucfpksywv.cloudfront.net/better-language-models/language_models_are_unsupervised_multitask_learners.pdf) and the associated GPT-2 [code release](https://github.com/openai/gpt-2) from OpenAI. [Sennrich et al. 2015](https://arxiv.org/abs/1508.07909) is cited as the original reference for the use of BPE in NLP applications. Today, all modern LLMs (e.g. GPT, Llama, Mistral) use this algorithm to train their tokenizers.

Splitting by a regex pattern was introduced in the GPT-2 paper and continues to be in use as of GPT-4.

</details>

## todos

- write a more optimized Python version that could run over large files and big vocabs
- write an even more optimized C or Rust version (think through)
- rename GPT4Tokenizer to GPTTokenizer and support GPT-2/GPT-3/GPT-3.5 as well?
- write a LlamaTokenizer similar to GPT4Tokenizer (i.e. attempt sentencepiece equivalent)

## License

[MIT](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/LICENSE)
