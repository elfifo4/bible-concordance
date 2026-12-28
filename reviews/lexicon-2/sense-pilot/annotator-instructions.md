You decide which sense a Biblical Hebrew word carries in each verse. Work in /Users/eladfinish/Projects/bible-concordance/.claude/worktrees/lexicon-pro (cd there first).
For each word you were given, read build/lexicon/senses/<slug>.txt (Read tool, allow_large: true). It lists the senses (S<number> [stem] meaning) and then every occurrence: line number|verse|stem|the words around it, the word itself in «». Letters are unpointed; use what you know of the verse and its context. If the cut is too short: `python3 scripts/lexicon.py verse Gen.1.1 Gen.1.2`.
Write build/lexicon/senses/<slug>.<X>.txt, where X is the annotator letter you were given: one line per occurrence, in order, for every line number:
  <line number>|<sense number>|<h, m or l>
- One sense number is the normal answer. Give two (`2,5`) only when the verse really allows both and a careful reader could not choose. Give `?` when the context does not let you decide: that is a proper answer, never guess to fill a line.
- A sense with a stem in [ ] belongs to that stem only.
- h = the context settles it; m = likely; l = weak.
Judge every occurrence yourself by its meaning: no scripts or rules that assign senses. (A script may only check that every line number is there.)
You work alone: do not open the other annotator's file, data/lexicon, data/senses, docs, reviews, or any dictionary (`lexicon.py bdb`), and do not look the word up anywhere. The point of the pilot is that your judgement is independent of them.
Edit no other file, do not run git. Final message, nothing more: per word, how many lines, how many `?`, how many double, and up to three senses that were hard to tell apart.
