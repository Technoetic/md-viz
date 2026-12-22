# minbpe

Minimal, clean code for the (byte-level) Byte Pair Encoding (BPE) algorithm commonly used in LLM tokenization. For people who want to read, understand and train a tokenizer of their own.

BPE starts with the bytes of a text and keeps replacing the most frequent pair of neighboring tokens with one new token:

<!-- md-viz:start:merges -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/merges-dark.svg">
  <img src="docs/merges.svg" width="640" alt="Three merges turn the 11 bytes of aaabdaaabac into 5 tokens. a+a becomes token 256, aa+a becomes 257 and aaa+b becomes 258. The text ends as the ids 258, 100, 258, 97, 99">
</picture>
<!-- md-viz:end:merges -->

[quick start](#quick-start) · [GPT-4 comparison](#inference-gpt-4-comparison) · [training](#training) · [special tokens](#special-tokens) · [files](#files) · [tests](#tests) · [exercise](#exercise) · [lecture](#lecture)

## quick start

1. Clone this repository and open its folder. `minbpe/` is imported from there.
2. Install the two libraries that it imports, `regex` and `tiktoken`:

   ```sh
   pip install -r requirements.txt
   ```

3. Run the example from the picture in Python:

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

| You want | You use |
|---|---|
| The simplest BPE, directly on text | [`BasicTokenizer`](#training) |
| Your own tokenizer built like GPT-4's, with special tokens | [`RegexTokenizer`](#training) |
| Exactly the tokens of GPT-4, already trained | [`GPT4Tokenizer`](#inference-gpt-4-comparison) |
| To see training on a real article | [`python train.py`](#files) |
| To write all of this yourself | [the exercise](#exercise) and [the lecture](#lecture) |

<details>
<summary>Why the ids start at 256, and how this compares with the Wikipedia example</summary>

The example is the one in the [Wikipedia article on BPE](https://en.wikipedia.org/wiki/Byte_pair_encoding). minbpe always allocates the 256 individual bytes as tokens, and then merges bytes as needed from there. So for us a=97, b=98, c=99, d=100 (their [ASCII](https://www.asciitable.com) values), and the first merge gets the id 256.

According to Wikipedia, 3 merges result in the string "XdXac", where X=ZY, Y=ab, and Z=aa. minbpe ends with the same five tokens, but its second merge is another one. After the first merge, `aa`+`a` and `a`+`b` both occur twice, and minbpe takes the pair that comes first. The end of `toy.vocab` shows it:

```text
[a][a] -> [aa] 256
[aa][a] -> [aaa] 257
[aaa][b] -> [aaab] 258
```

</details>

## inference: GPT-4 comparison

`GPT4Tokenizer` gives the same tokens as the GPT-4 tokenizer in [tiktoken](https://github.com/openai/tiktoken):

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

Under the hood, it is just a light wrapper around `RegexTokenizer`, passing in the merges and the special tokens of GPT-4. It is pretrained, so it has no `train`, `save` or `load`.

<details>
<summary>Special tokens match as well: the same comparison with <code>&lt;|endoftext|&gt;</code></summary>

```python
text = "<|endoftext|>hello world"

# tiktoken
import tiktoken
enc = tiktoken.get_encoding("cl100k_base")
print(enc.encode(text, allowed_special="all"))
# [100257, 15339, 1917]

# ours
from minbpe import GPT4Tokenizer
tokenizer = GPT4Tokenizer()
print(tokenizer.encode(text, allowed_special="all"))
# [100257, 15339, 1917]
```

</details>

## training

Unlike tiktoken, this code allows you to train your own tokenizer. There are two paths. `RegexTokenizer` first splits the text by categories, so that no token crosses their borders; `BasicTokenizer` does not:

<!-- md-viz:start:split -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/split-dark.svg">
  <img src="docs/split.svg" width="640" alt="BasicTokenizer sees one piece of text, RegexTokenizer sees six. The text hello123!!!? (안녕하세요!) is split into hello, 123, !!!?, space and bracket, 안녕하세요, and !). Merges happen only inside a piece">
</picture>
<!-- md-viz:end:split -->

**`BasicTokenizer`**, if you don't want the complexity of regex patterns and don't care for special tokens:

```python
from minbpe import BasicTokenizer
tokenizer = BasicTokenizer()
tokenizer.train(very_long_training_string, vocab_size=4096)
tokenizer.encode("hello world") # string -> tokens
tokenizer.decode([1000, 2000, 3000]) # tokens -> string
tokenizer.save("mymodel") # writes mymodel.model and mymodel.vocab
tokenizer.load("mymodel.model") # loads the model back, the vocab is just for vis
```

**`RegexTokenizer`**, if you want to follow along with what OpenAI did for their text tokenizer. The calls are the same, and the GPT-4 pattern is the default:

```python
from minbpe import RegexTokenizer
tokenizer = RegexTokenizer()
tokenizer.train(very_long_training_string, vocab_size=32768)
tokenizer.encode("hello world") # string -> tokens
tokenizer.decode([1000, 2000, 3000]) # tokens -> string
tokenizer.save("tok32k") # writes tok32k.model and tok32k.vocab
tokenizer.load("tok32k.model") # loads the model back from disk
```

You'd want to change the vocabulary size depending on the size of your dataset. In principle and to my knowledge, if you train the `RegexTokenizer` on a large dataset with a vocabulary size of 100K, you would reproduce the GPT-4 tokenizer.

### special tokens

Special tokens get the ids after the last merge. With a `vocab_size` of 32768:

| Ids | Tokens |
|---|---|
| 0 to 255 | raw bytes |
| 256 to 32767 | merges (32768-256 of them) |
| 32768 and up | your special tokens |

```python
from minbpe import RegexTokenizer
tokenizer = RegexTokenizer()
tokenizer.train(very_long_training_string, vocab_size=32768)
tokenizer.register_special_tokens({"<|endoftext|>": 32768})
tokenizer.encode("<|endoftext|>hello world", allowed_special="all")
```

Just like in tiktoken, you have to declare explicitly in the call to `encode` that special tokens may be parsed:

| `allowed_special` | A special token in the text |
|---|---|
| not given | raises an error |
| `"all"` | becomes its id |
| `"none"` | is encoded as ordinary text |
| a set, such as `{"<\|endoftext\|>"}` | becomes its id if it is in the set, otherwise ordinary text |

> [!WARNING]
> Allowing special tokens can become a major footgun: attacker-controlled data (e.g. user prompts) is then tokenized with special tokens.

## files

| File | What it holds |
|---|---|
| [minbpe/base.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/base.py) | `Tokenizer`, the base class to inherit from: `train`, `encode` and `decode` stubs, save/load, a few helper functions |
| [minbpe/basic.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/basic.py) | `BasicTokenizer`, the simplest implementation, runs directly on text |
| [minbpe/regex.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/regex.py) | `RegexTokenizer`, splits the text by a regex pattern first and handles special tokens. The split was introduced in the GPT-2 paper and continues to be in use as of GPT-4 |
| [minbpe/gpt4.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/minbpe/gpt4.py) | `GPT4Tokenizer`, recovers the exact merges of GPT-4 and handles some unfortunate (and likely historical?) 1-byte token permutations |
| [train.py](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/train.py) | Trains the first two tokenizers on [tests/taylorswift.txt](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/tests/taylorswift.txt) (this is the Wikipedia entry for her kek) and saves the vocab to `models/` for visualization. Runs in about 25 seconds on my (M1) MacBook |

All of these files are very short and thoroughly commented. I tried hard to keep the code itself clean, readable and hackable. You should not feel scared to read the code and understand how it works.

## tests

The tests are also a nice place to look for more usage examples. They are in the `tests/` directory and use pytest:

```sh
pip install pytest
pytest -v .
```

## exercise

For those trying to study BPE, here is the advised progression exercise for how you can build your own minbpe step by step. See [exercise.md](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/exercise.md).

## lecture

I built the code in this repository in this [YouTube video](https://www.youtube.com/watch?v=zduSFxRajkE). You can also find the first part of this lecture in text form in [lecture.md](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/lecture.md).

## background

The BPE algorithm is "byte-level" because it runs on UTF-8 encoded strings. It was popularized for LLMs by the [GPT-2 paper](https://d4mucfpksywv.cloudfront.net/better-language-models/language_models_are_unsupervised_multitask_learners.pdf) and the associated GPT-2 [code release](https://github.com/openai/gpt-2) from OpenAI. [Sennrich et al. 2015](https://arxiv.org/abs/1508.07909) is cited as the original reference for the use of BPE in NLP applications. Today, all modern LLMs (e.g. GPT, Llama, Mistral) use this algorithm to train their tokenizers.

## community extensions

* [gnp/minbpe-rs](https://github.com/gnp/minbpe-rs): A Rust implementation of `minbpe` providing (near) one-to-one correspondence with the Python version

## todos

- write a more optimized Python version that could run over large files and big vocabs
- write an even more optimized C or Rust version (think through)
- rename GPT4Tokenizer to GPTTokenizer and support GPT-2/GPT-3/GPT-3.5 as well?
- write a LlamaTokenizer similar to GPT4Tokenizer (i.e. attempt sentencepiece equivalent)

## License

[MIT](https://github.com/karpathy/minbpe/blob/1acefe89412b20245db5a22d2a02001e547dc602/LICENSE)
