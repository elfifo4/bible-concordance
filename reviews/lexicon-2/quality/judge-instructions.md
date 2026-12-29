# Instructions for a judge of the concise glosses

You judge short Hebrew glosses of Biblical Hebrew and Aramaic words. They are shown in an app when a reader taps a word; the reader is an ordinary Hebrew speaker, not a linguist.
Each item in the sheet has a header (Strong number|id|headword|part of speech|n=occurrences), sources (S = Strong, BDB = Brown-Driver-Briggs with sense tags and ‹verses›, v = verses, c = commentators), and one gloss (X) or two rival glosses (X and Y). The order of X and Y is random.

Score every gloss by itself on five axes, whole numbers 1-5:
1. correct: 5 = true for the word in the Bible; 3 = partly true or true for some verses only; 1 = wrong.
2. complete: 5 = no sense is missing that a reader would misread a verse without; 3 = a real gap; 1 = the main sense is missing. Not a count of details.
3. biblical: 5 = the sense in Biblical language; lower when a modern Hebrew sense is read into it or a late idea is presented as the word's meaning.
4. clear: 5 = a layman understands it at first reading, good Hebrew, not circular, not vague; lower when it is overloaded, clumsy or hard to follow.
5. doubt: 5 = certainty is stated as the sources allow (a clear word needs no doubt, so a plain gloss of it is 5); lower when a real dispute is hidden, and equally when doubt is invented or a marginal view is given weight.

Length is not a merit. A verse reference or an extra clause earns nothing by being there: it helps only if the reader understands more, and costs clarity if not. If two glosses are equally good, give them equal scores. Do not guess which gloss is older or newer, and do not let a guess affect a score.
Judge from the sources in the item and your own knowledge of the Bible. If you need more: `python3 scripts/lexicon.py bdb "<strong|id>"`, `... occ "<strong|id>"`, `... verse Gen.1.1`, `... comm Lev.21.4 --word בעל`. Read nothing else in the repository (not data/, docs/, reviews/, other files in build/, and no git): it would tell you which gloss is which.

Output: one line per gloss, in the order of the sheet, X and then Y:
strong|id|X|correct|complete|biblical|clear|doubt|<up to 10 Hebrew words: the reason for the lowest score, or empty>
Judge every item yourself; no script that produces scores.
