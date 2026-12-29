## Local evidence and progress tools

For long user-supplied text banks, `python3 scripts/prep.py index FILE.md` lists line ranges for common E/S headings, possible links, repeated IDs and export count mismatches. Use it once per relevant local file. It cannot read PDF or verify relevance. Inspect the actual passages, unnumbered notes and corrections. Missing IDs do not imply an empty library.

For file progress and sheets use a temporary UTF-8 snapshot outside this skill. Start from `python3 scripts/prep.py example` and replace the sample. Use lang zh, zh-Hant or en and the actual employer's policy normal, self-only or prohibited. Use stable main IDs in items. Keep source attribution and status open, pending, skip, own or ready. Use outline for own text. Only real attempts get practice notes. For ready keep facts, answer, intent, structure, exact first sentence in opening, stem cues and optional reminder. For story answers set story and cue_story to the same stable incident ID. Include evidence_ref (original locators), angle (question focus) and focus (the specific action or evidence) together. Older files without these three fields remain readable. Avoid stale or duplicate speeches.

In normal mode keep optional predicted children in the parent's probes. When a child has its own answer, set the parent's story even if open. Include prepared with answer, facts and matching parent_story. For example, if story is "guide":
`[{"id":"Q01.1","question":"Who tested it?","prepared":{"answer":"A clerk tested it.","facts":"Clerk trial","parent_story":"guide"}}]`
Omit prepared for undrafted children. Keep an optional practice note separately. Set top-level show_probes to true only when asked to show child questions on cards. Do not include probes under restricted policies.

Run `python3 scripts/prep.py check FILE.json` before delivery. Fix inconsistencies against evidence. Checks cannot verify truth or meaning. Use the export command below for delivery. With no execution tools deliver the same structure in chat.

## Saved plan review

For a saved normal-mode plan use `python3 scripts/prep.py review FILE.json`. Keep items in original priority order. Optional top-level minutes is the remaining whole-minute budget. Per item store self_check (solid, shape, blocked, try, unknown), tier (core or other), task (auto, draft, practice, try, own, later), behavioral (boolean) and the stable event in story. Use status skip for explicit skips. For a gap set dig with gap, state (asking, proposed, confirmed, closed), asked (ordered list of up to three prompts already asked), optional unknowns and note. For a proposed update include note, event and source. For confirmed also include basis recording actual user confirmation. These notes stay in progress. Omit dig for restricted policies.

Review returns only a suggested order, time caps, no-hint IDs, gap counters and repeated event groups. Preserve explicit order and user overrides. Account for any time reserved for review. Check actual evidence before offering a swap. A waiting prompt needs the user's reply. Reaching the limit permits processing the last reply but no new question about that gap. No library write is performed.

## Deliver files

Run `python3 scripts/export.py FILE.json --out NEW_DIRECTORY` for a bundle. The directory must be new. For a subset use `--only answers`, `--only sheet`, `--only progress`, `--only html`, `--only pdf` or comma-separated choices. For selected main questions use `--ids Q02,Q04` on study files. Progress covers the whole job. Use only the requested outputs. Optional item fields are why (fit), private_until_attempt (boolean) and include_in_study (boolean). Mark any held-back trial as private. Use behavioral=false for non-story questions and omit story and cue_story when inapplicable. Keep such drafts out of a user's view, including visible progress. Keep authoritative answers, cues and evidence synchronized before running.

Check the JSON receipt, open each produced file and hand it to the user. Only list delivered paths. A fallback may be .md for answers or printable .html for PDF. For PDF the renderer can use ReportLab with a suitable local TrueType font, or local LibreOffice. No tool installation or uploading is needed. If no file delivery is possible use Handoff's in-chat fallback. Never expose the staging JSON.

## Evidence, practice and recovery

For new normal-mode snapshots create an events object keyed by incident ID. For each entry use revision (positive integer), source, and applicable text fields me, others, decision, result and unknown. Bind each related answer, including cross-story references, with evidence_versions such as {"E03":1}. Use story as incident ID, not a tag for each angle. Preserve source IDs in evidence_ref. Never invent facts to fill fields.

To apply a confirmed correction run `python3 scripts/prep.py correct OLD.json --patch CHANGE.json --out NEW.json`. Example patch:
`{"event":"E03","expected_revision":1,"confirmed":true,"facts":{"me":"Compiled feedback","decision":"Supervisor approved","unknown":"No effect measured","source":"User correction"},"also":["Q05"]}`
Use a complete replacement record with unchanged true details. For an unversioned legacy event use 0. Include alias-linked items via also. Rebuild flagged items including their dependent probes before use. Keep corrected_at as the history boundary. Recheck each claim, then remove recheck, restore appropriate status and link the current revision. An unresolved item stays pending. Do not assign credit from a retired attempt. Program checks supplement semantic review.

Record attempts in order per item, e.g. `{"kind":"main","result":"miss","support":"cue","issue":"Answered design instead of evaluation"}`. Kind main, probe, select or transfer. Result hit, partial or miss. Support none, cue or full. Add prompt and unseen=true only for genuinely new selection or transfer tasks. For a blind trial set try_at to the prior length of attempts, lock until a new main attempt. Pure practice notes from old sessions are imperfect, use clear observations only. Clear a one-shot task after doing it. Run review again. Store only neutral prompts and resume logistics in brief, next, dig.asked and child questions.

For a real debrief use the debrief list with asked, source (verbatim or recall), match (direct, partial, miss, unknown), matching id only for direct/partial and optional difficulty, next, round, reported_result. Only after the user opts into another drill, link practice_id to an existing main ID, include next, and set practice_from to its current attempt count. A later attempt clears this priority. Run `python3 scripts/prep.py debrief FILE.json` for counts and next drills. This counts reported questions only. Never edit the original predictions into hits. Check and review accept an exported progress Markdown file directly.
