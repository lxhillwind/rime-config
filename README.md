# rime-config

## 本仓库包含如下内容

### [lua/aux_code.lua](lua/aux_code.lua)
- 实现了 **自定义短语** 功能, 用于以挂接辅助码的方式来支持编码方案 (例如小鹤音形, 五笔等);

![自定义短语](pic/自定义短语.png)

- 实现了 **直接辅助码** 功能, 将 "自定义短语" 中的编码第三位作为辅助码来筛选词语;
    - 在输入编码为 5 / 7 / 9 时生效, 对应二字词 / 三字词 / 四字词 (更长的输入就没有必要了);
    - 为了实现的简单, 辅助码仅支持 1 位;
    - 辅助码支持词中任意字;
    - 有同名 TSV 时, 优先使用 TSV 中的筛词键.

![直接辅助码](pic/辅助码.png)

- 由于版权因素, 本仓库并不提供 "自定义短语" 文件 (即下方说明的 "lua/flypy-shanren.ini").

### [lua/top_translator.lua](lua/top_translator.lua)
- 复制自 <https://ksqsf.moe/posts/2023-06-01-rime-double-pinyin/>; 用于处理混用 table_translator 和 script_translator 时的造词问题.

### [default.custom.yaml](default.custom.yaml)
- 个人配置入口.

### [flypy_shanren.schema.yaml](flypy_shanren.schema.yaml)
- 辅助码作为音节的一部分, 参与组词; 使用白霜词库 (rime-frost).
- Tab 键引导使用形码组词.
- 其中包含了上述 lua 插件的使用说明;

引用如下:

```yaml
  engine/filters/@before 0: lua_filter@*aux_code
  '*aux_code/tags': [abc]  # 只处理普通拼写, 保留反查的候选注释.

  ## lua_filter: aux_code 的配置
  aux_code/file: flypy-shanren.ini  # 全字集的 INI 较大, 在 Windows 上加载可能较慢.
  aux_code/phrase: false  # 禁用 Lua 插入自定义短语
  #aux_code/filter: false  # 取消注释来禁用辅助码筛词
```

### [_flypy_shanren_fixed.schema.yaml](_flypy_shanren_fixed.schema.yaml)

将单字以固态词典的方式提供, 确保候选顺序.

### [gen-flypy-shanren.py](gen-flypy-shanren.py)

从本地字表、拼音数据、山人码表和简码表生成主词典、固定单字词典、双拼反查词典、声调词典和常用字版辅助码文件.

生成前, 在 Rime 目录下准备第三方数据. 可以克隆上游仓库, 也可以只下载下表所列文件, 放到对应位置.

```sh
git clone https://github.com/mozillazg/pinyin-data.git third_party/pinyin-data
git clone https://github.com/shengdoushi/common-standard-chinese-characters-table.git third_party/common-standard-chinese-characters-table
git clone https://github.com/siuze/ShanRenMaLTS.git third_party/ShanRenMaLTS
```

| 来源 | 本地路径 |
| --- | --- |
| [pinyin-data](https://github.com/mozillazg/pinyin-data) | `third_party/pinyin-data/pinyin.txt` |
| [通用规范汉字表](https://github.com/shengdoushi/common-standard-chinese-characters-table) | `third_party/common-standard-chinese-characters-table/level-1.txt` |
| [山人码 LTS 字根表](https://github.com/siuze/ShanRenMaLTS/blob/master/src/data/字根码表.csv) | `third_party/ShanRenMaLTS/src/data/字根码表.csv` |
| [山人码 LTS 单字拆分表](https://github.com/siuze/ShanRenMaLTS/blob/master/src/data/单字表.csv) | `third_party/ShanRenMaLTS/src/data/单字表.csv` |

第三键取整字的山人码首键, 第四键按山人单字拆分表的最后一个字根查字根码表. 字本身就是字根或找不到可用的末根时, 沿用整字山人码的前两键.

### [quanpin_shared.dict.yaml](quanpin_shared.dict.yaml)

全拼和九宫格全拼共用的词典入口.

### [quanpin.schema.yaml](quanpin.schema.yaml)

全拼.

### [t9_quanpin.schema.yaml](t9_quanpin.schema.yaml)

九宫格全拼.

### [_shanren.schema.yaml](_shanren.schema.yaml)

山人码LTS 作为反查码.

### [gen-shorter-shanren.py](gen-shorter-shanren.py)

用于根据山人码生成更短的编码 (填充空洞).

### [_flypy_shanren_lookup.schema.yaml](_flypy_shanren_lookup.schema.yaml)

全字集的双拼反查方案文件, 用于显示原始的山人码.

### [_pinyin_data.schema.yaml](_pinyin_data.schema.yaml)

声调数据的方案文件.

## 本仓库未包含的文件

### lua/flypy-shanren.ini
- `编码,序号=字词` 格式的 "自定义短语" (不满足这个格式的行会被忽略);
- 当然, 你可以将其改成其他文件名; 在方案中修改 `aux_code/file`, 并同步改名对应的 TSV 即可.
- 同名 `.tsv` 保存筛词键和候选形码提示, 随 INI 一起加载.
- 文件头示例:

ini:

```dosini
a,1=啊
a,2=按
a,3=|
aa,1=啊
aa,2=阿
aa,3=|
aaj,1=锕
```

tsv:

```tsv
字	筛词键	候选提示
〇	o	ol
㑇	r	rx
㑊	r	rw
㕮	o	ox
㖏	o	ot
㘎	o	ox
㙍	t	tx
㙘	t	tn
㙦	r	rt
```

### _flypy_shanren_fixed.dict.yaml
- rime 格式的固定单字词典, 由 `gen-flypy-shanren.py` 生成;
- 相比上述 lua 实现的 "自定义短语" 的缺点: 如果字词次序有空洞, 候选位置无法保证;
- 文件头:

```yaml
# encoding: utf-8
# 由 gen-flypy-shanren.py 生成.
---
name: _flypy_shanren_fixed
version: "0.1"
sort: by_weight
use_preset_vocabulary: false
...
```

### lua/flypy-short.ini
- 一简码和二简码的分隔符;
- 用来区分固定字和 script_translator 的单字;
- 例如, a => `啊 按 |`, aa => `啊 阿 |`; `lua/flypy-short.ini` 一起保存固定候选和 `|`, 可以手工调整:

```dosini
# 其他行省略
a,3=|
aa,3=|
```

### flypy_shanren.dict.yaml

简体字库 / 词库.

- 由 `gen-flypy-shanren.py` 生成, 引用 `cn_dicts/base.dict.yaml` 作为扩充词库 (注意词库中的编码也需先转换成小鹤双拼; 见下方紧邻的说明);
- 其中包含音形码编码 (以支持输入音形码来造词), 例如 `aa_ot`;
- 这个文件的文件头如下:

**注意从全拼版更新本地 `cn_dicts/` 中的词典文件时, 需要先转换为小鹤双拼. 转换命令可参考 `quanpin_shared.dict.yaml` 的文件头.**

```yaml
# encoding: utf-8
# 由 gen-flypy-shanren.py 生成.
---
name: flypy_shanren
version: "0.1"
sort: by_weight
use_preset_vocabulary: false
import_tables:
  - cn_dicts/base
...
```

### _flypy_shanren_lookup.dict.yaml

单字反查词典. 生成时使用固定简码和 8105 字表, 再从 `third_party/pinyin-data/pinyin.txt` 和山人码表补充其他字的二、三、四码.

### _shanren.dict.yaml

- 在 [flypy_shanren.schema.yaml](flypy_shanren.schema.yaml) 中用作反查;
- 这个文件的文件头如下:

```yaml
# 山人码LTS单字码表+缩减编码
# encoding: utf-8
---
name: _shanren
version: "2024-12-13"
sort: by_weight
use_preset_vocabulary: false
columns:
  - text #字词
  - code #编码
  - weight #权重
import_tables:
  - ShanRenMaLTS.words
...

# :exec 'normal jdG' | r !python3 ./gen-shorter-shanren.py
```

### ShanRenMaLTS.words.dict.yaml

山人码LTS 的码表. `_shanren.dict.yaml` 直接导入这份词典, 需放在 Rime 目录根部随方案分发.

### _pinyin_data.dict.yaml

声调数据; 根据本地 `third_party/pinyin-data/pinyin.txt` 整理为 rime dict 格式, 用作反查显示声调. 数据来自 [pinyin-data](https://github.com/mozillazg/pinyin-data), 由 `gen-flypy-shanren.py` 生成词典.

## 致谢

- <https://github.com/HowcanoeWang/rime-lua-aux-code> RIME输入法辅助码音形分离插件; 本仓库的 lua 代码改动自此.
- <https://ksqsf.moe/posts/2023-06-01-rime-double-pinyin/> 同时启用 script / table 翻译器并保留造词功能; [lua/top_translator.lua](lua/top_translator.lua) 文件复制自此.
- <https://github.com/gaboolic/rime-frost> 本仓库使用此处的 cn_dicts 作为字频来源 / 词库.
- <https://github.com/siuze/ShanRenMaLTS> 使用山人码作为反查.
