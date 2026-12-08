# MorphHB corpus audit and reading variants

## Status
The PR now includes a full-corpus integration job that clones upstream MorphHB, records the checked-out commit SHA and runs the importer across the WLC XML directory. **A successful run has not yet been verified.** The integration test currently checks that 39 book XML files are present, each has verses, and the extracted JSONL exceeds 100,000 records; this is a smoke test, **not an independent verse-by-verse completeness proof**.

## Ketiv / Qere
MorphHB uses `<w type="x-ketiv">` for written readings and `<note type="variant"><rdg type="x-qere"><w>...</w></rdg></note>` for alternative readings. Qere may have a different number of words than ketiv, or occur without a directly paired written token.

The importer now labels written ketiv records and **does not count Qere note words as additional written-token occurrences**. It does not classify Qere lexical senses. Those are separate requirements before a concordance can claim to cover both reading traditions. In particular, never silently discard Qere when building a final released concordance.

**Update 2026-12-08:** Qere alternatives are persisted. The sidecar records each reading's own word ids and the Ketiv span it replaces (`ketivAlignment` only when 1:1), and every letter file stores them as `qereVariants` under the entry of their lemma (`docs/DATA_MODEL.md`). `concordance.py audit --all` checks every stored variant against the sidecar and that all 1,260 readings are stored or listed in `unresolved.json`; nothing is silently discarded. The site shows "קרי: …" next to the Ketiv occurrence.

## Remaining release gates
1. Run CI integration against real MorphHB and fix failures.
2. Compare per-book verse IDs and token counts with an independently generated reference baseline, not merely a nonzero count.
3. ~~Persist Qere variant records, including unpaired variants and one-to-many alignments.~~ **Closed 2026-12-08** (`qereVariants`, see above).
4. Pin the exact upstream revision in the workflow instead of following the floating default branch.
5. Check missing IDs, multiple words per written token, and source-specific segmentation.

## Letter ו pilot
Start lemma extraction only after real-source import succeeds. Do not select all surface forms beginning with ו: many are words with the conjunction prefix and belong to another headword.
