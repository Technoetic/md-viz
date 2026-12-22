# minbpe

Minimal, clean code for the (byte-level) Byte Pair Encoding (BPE) algorithm commonly used in LLM tokenization. Read it to understand how text becomes tokens, or use it to train your own tokenizer.

BPE starts with the bytes of the text and keeps merging the most frequent pair into a new token:

<!-- md-viz:start:merges -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/merges-dark.svg">
  <img src="assets/merges.svg" width="640" alt="Three merges turn the 11 bytes of aaabdaaabac into 5 tokens. The most frequent pair becomes a new token each time: aa is 256, aaa is 257, aaab is 258. The result is 258, 100, 258, 97, 99">
</picture>
<!-- md-viz:end:merges -->

[quick start](#quick-start) · [which tokenizer](#which-tokenizer) · [GPT-4 comparison](#inference-gpt-4-comparison) · [training](#training) · [files](#files) · [tests](#tests) · [exercise](#exercise) · [lecture](#lecture)

## quick start

1. Get the code and its two dependencies, `regex` and `tiktoken`:

   ```sh
   git clone https://github.com/karpathy/minbpe
   cd minbpe
   pip install -r requirements.txt
   ```

2. Run the example from the picture in Python, inside that folder:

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

3. Train on a real text, [tests/taylorswift.txt](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/tests/taylorswift.txt) (the Wikipedia entry for her kek). `python train.py` trains the two major tokenizers and saves their vocab to `models/` for visualization, in about 25 seconds on my (M1) MacBook.

<details>
<summary>How this compares with the Wikipedia article on BPE</summary>

The [Wikipedia article](https://en.wikipedia.org/wiki/Byte_pair_encoding) uses the same text and gets "XdXac" after 3 merges, where X=ZY, Y=ab, and Z=aa. The result here has the same shape, with 258 for X.

- minbpe always allocates the 256 individual bytes as tokens and merges from there. So a=97, b=98, c=99, d=100 (their [ASCII](https://www.asciitable.com) values), and the first merge gets 256.
- The second merge differs. After (a,a) became 256, several pairs occur twice. minbpe takes the first one it saw, so 257 is "aaa" and not "ab". The third merge gives "aaab" either way.

</details>

## which tokenizer

All of them encode text to tokens and decode tokens to text.

| You want | You use |
|---|---|
| The simplest BPE, directly on text | `BasicTokenizer`, see [training](#training) |
| To train the way GPT-4 did: text split by categories, special tokens | `RegexTokenizer`, see [training](#training) |
| Exactly the tokens of GPT-4, already trained | `GPT4Tokenizer`, see [GPT-4 comparison](#inference-gpt-4-comparison). It cannot be trained, saved or loaded |
| To build your own, step by step | [exercise](#exercise) |
| An explanation, as video or text | [lecture](#lecture) |

`RegexTokenizer` first splits the text into letters, numbers and punctuation, so no merge crosses a category boundary. Here are both after `train.py`, on the text "in May, 2023" (a dot is a space):

<!-- md-viz:start:split -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/split-dark.svg">
  <img src="assets/split.svg" width="640" alt="BasicTokenizer glues punctuation to a number, RegexTokenizer keeps them apart. The text in May, 2023 becomes 4 tokens with BasicTokenizer, one of them is comma, space and 2023 together. RegexTokenizer makes 6 tokens: the comma, the space and the digits are separate">
</picture>
<!-- md-viz:end:split -->

This split was introduced in the GPT-2 paper and continues to be in use as of GPT-4.

## inference: GPT-4 comparison

`GPT4Tokenizer` gives the same tokens as [tiktoken](https://github.com/openai/tiktoken), also for special tokens:

```python
import tiktoken
from minbpe import GPT4Tokenizer
enc = tiktoken.get_encoding("cl100k_base")
tokenizer = GPT4Tokenizer()

text = "hello123!!!? (안녕하세요!) 😉"
print(enc.encode(text))       # tiktoken
print(tokenizer.encode(text)) # ours
# both: [15339, 4513, 12340, 30, 320, 31495, 230, 75265, 243, 92245, 16715, 57037]

text = "<|endoftext|>hello world"
print(enc.encode(text, allowed_special="all"))       # tiktoken
print(tokenizer.encode(text, allowed_special="all")) # ours
# both: [100257, 15339, 1917]
```

Under the hood, it is just a light wrapper around `RegexTokenizer`, passing in the merges and the special tokens of GPT-4.

> [!WARNING]
> Just like with tiktoken, you have to ask for special tokens explicitly. Otherwise this can become a major footgun, unintentionally tokenizing attacker-controlled data (e.g. user prompts) with special tokens.

| `allowed_special` | A special token in the text |
|---|---|
| `"none_raise"` (default) | raises an error |
| `"none"` | is encoded like ordinary text |
| `"all"` | becomes its special token |
| a set, e.g. `{"<\|endoftext\|>"}` | becomes its special token if it is in the set, otherwise ordinary text |

## training

Unlike tiktoken, this code allows you to train your own tokenizer. In principle and to my knowledge, if you train the `RegexTokenizer` on a large dataset with a vocabulary size of 100K, you would reproduce the GPT-4 tokenizer.

```python
from minbpe import RegexTokenizer
tokenizer = RegexTokenizer() # splits with the GPT-4 pattern by default
tokenizer.train(very_long_training_string, vocab_size=32768)
tokenizer.encode("hello world") # string -> tokens
tokenizer.decode([1000, 2000, 3000]) # tokens -> string
tokenizer.save("tok32k") # writes tok32k.model and tok32k.vocab
tokenizer.load("tok32k.model") # loads the model back, the vocab is just for vis
```

- Change the vocabulary size depending on the size of your dataset.
- If you don't want the complexity of regex patterns and don't care for special tokens, use `BasicTokenizer`. These calls are the same, for example with `vocab_size=4096`.

**Special tokens** come after all other tokens. With a vocab_size of 32768 the ids are:

| Ids | Tokens |
|---|---|
| 0 to 255 | the raw bytes |
| 256 to 32767 | the merges (32768-256 of them) |
| from 32768 | your special tokens |

```python
tokenizer.register_special_tokens({"<|endoftext|>": 32768})
tokenizer.encode("<|endoftext|>hello world", allowed_special="all")
```

## files

All of these are very short and thoroughly commented. I tried hard to keep the code itself clean, readable and hackable. You should not feel scared to read the code and understand how it works.

| File | What is in it |
|---|---|
| [minbpe/base.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/base.py) | `Tokenizer`, the base class to inherit from: `train`, `encode` and `decode` stubs, save/load, a few common utility functions |
| [minbpe/basic.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/basic.py) | `BasicTokenizer`, BPE directly on text |
| [minbpe/regex.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/regex.py) | `RegexTokenizer`, adds the split by a regex pattern and special tokens |
| [minbpe/gpt4.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/gpt4.py) | `GPT4Tokenizer`, recovers the exact merges from tiktoken and handles some unfortunate (and likely historical?) 1-byte token permutations |
| [train.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/train.py) | trains the first two on the sample text |

## background

The algorithm is "byte-level" because it runs on UTF-8 encoded strings. It was popularized for LLMs by the [GPT-2 paper](https://d4mucfpksywv.cloudfront.net/better-language-models/language_models_are_unsupervised_multitask_learners.pdf) and the associated GPT-2 [code release](https://github.com/openai/gpt-2) from OpenAI. [Sennrich et al. 2015](https://arxiv.org/abs/1508.07909) is cited as the original reference for the use of BPE in NLP applications. Today, all modern LLMs (e.g. GPT, Llama, Mistral) use this algorithm to train their tokenizers.

## tests

The tests in `tests/` use pytest and are also a nice place to look for more usage examples:

```sh
pip install pytest
pytest -v .
```

## community extensions

* [gnp/minbpe-rs](https://github.com/gnp/minbpe-rs): A Rust implementation of `minbpe` providing (near) one-to-one correspondence with the Python version

## exercise

For those trying to study BPE, [exercise.md](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/exercise.md) is the advised progression for building your own minbpe step by step.

## lecture

I built the code in this repository in this [YouTube video](https://www.youtube.com/watch?v=zduSFxRajkE). You can also find this lecture in text form in [lecture.md](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/lecture.md).

## todos

- write a more optimized Python version that could run over large files and big vocabs
- write an even more optimized C or Rust version (think through)
- rename GPT4Tokenizer to GPTTokenizer and support GPT-2/GPT-3/GPT-3.5 as well?
- write a LlamaTokenizer similar to GPT4Tokenizer (i.e. attempt sentencepiece equivalent)

## License

MIT
