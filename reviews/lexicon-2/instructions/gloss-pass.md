# Third pass over the concise glosses (30.12.2026)

The concise gloss (NOW) is what a reader of a Hebrew Bible app sees when tapping a word: an ordinary Hebrew speaker, not a linguist. In lists only the part before the first ";" is shown. Under it stands the entry's own extended text, already reviewed twice against BDB and the commentators: S = senses (number|stem|certainty c/p/d, f = figurative|meaning|verses|sources), P = phrases, N = notes. JUDGE = what a blind judge disliked in NOW.

A blind comparison found two faults. In about one of six glosses that were never changed, a sense that S knows is missing from the gloss (שאל: no "to ask a question"; קהל: no army or throng of nations; זוב: no "to waste away with hunger", Lam 4:9). And glosses of frequent words became crowded lists.

## Decide for each entry
Header "senses": would a reader who has only NOW misunderstand a verse listed in S? Add a sense when it is truly different from what NOW says and
 - it is a main or common sense, or
 - it is rare but the verse would be misread without it (then name the verse).
Do NOT add: a sub-distinction of BDB (object, preposition, subject), a figurative use that follows by itself from the main sense, a passive or reflexive that follows from the active, a rare disputed reading (d) unless NOW states the other one as certain about that very verse, a detail already implied. Most glosses are right as they are: OK is the normal answer. Correct also a real error you see (modern sense, vague or circular wording).
Header "crowded": make it shorter and easier while keeping every sense without which a known verse would be misread. Main sense first; join neighbouring senses into one plain word; drop verse references that do not help; drop sub-uses that follow from the main sense (they stay in S). Good targets: up to about 120 characters, at most 5 parts. If nothing can go without loss, OK. Never drop: euphemisms and opposites (ברך = to curse), sense changes between stems, and a sense whose absence was the reason for an earlier correction when it changes the meaning of a well-known verse.
Header "judged": weigh the remark; accept it only if S or the sources bear it out.

## Style of a new gloss
Hebrew, natural and plain. Keep NOW's good wording and change as little as needed. Main, most frequent, concrete sense first. A verb in the infinitive, a noun by a noun. At most two sentences, period at the end, no "|" and no ";" inside brackets. Hard limit 160 characters (220 when there are four S lines or more); aim well below: a longer gloss is a cost, so when adding, look for something to cut. Never the defined word itself, not even inflected. No grammar terms a layman does not know (בינוני, כשם עצם, יוצא); stem names are fine: "בהפעיל", "בבניין פועל" (never plain "בפועל"), Aramaic "בהפעל". An Aramaic entry opens with "בארמית:". Another view: "ויש המפרשים: …". Verses as "איוב ב׳, ט׳". Do not claim anything that S, N or the sources do not say.
Tools for a real doubt: `python3 scripts/lexicon.py bdb "<strong|id>"`, `occ "<strong|id>" --stem piel --max 40`, `verse Job.2.9`, `comm Lev.21.4 --word בעל`.

## Output
One line per entry, in the order of the batch:
OK|strong|lexId
G|strong|lexId|<new gloss>|<type>|<severity>|<Hebrew, up to 20 words: what was lacking or crowded in NOW>
type: wrong, missing-sense, vague, circular, modern, unsupported, missing-doubt, unclear (also for crowded), grammar, other. severity: critical (a central verse is misunderstood), major (an important sense missing), minor.
Judge every entry yourself; no script that produces verdicts. Then run the check named in your task until 0 errors.

## The separate reviewer (review-NN.txt: NOW, NEW, WHY, then S/P/N)
You did not write NEW and owe it nothing. Try to refute it: is it true; does S bear it out; is what it adds really needed; did it drop a sense a reader needs; is it as clear and natural as NOW, and does the part before the first ";" stand alone? Verdict per entry:
OK|strong|lexId                      NEW is better than NOW and has no fault
G|strong|lexId|<better gloss>|<type>|<severity>|<why, about NOW>      NOW needs a change, but NEW has a fault
BACK|strong|lexId|<why, Hebrew>      NOW was as good or better

## Round "terms" (31.12.2026)
Header "terms": NOW is right but holds a grammar term an ordinary reader does not know (בינוני, כשם עצם, מילת זיקה, המספר הסודר, סמיכות, אוגד). NEW says the same in plain words. The reviewer checks above all that the meaning did not move: every sense NOW gave is still there, nothing new is claimed that S does not bear out, and the sentence reads naturally without the term. BACK is wrong only when the term really has to go; then give a better gloss (G). Work files: `gloss_pass.py --round terms`.
