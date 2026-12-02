# Manual Validation: Reviewer Guide and Classification Definitions

BMEN 600 Group 2 (Synergy). Independent review of 200 FDA MAUDE breast implant reports received from 2020 to 2025.

## 1. Purpose

The automated classification assigns complication labels to each report from three sources: FDA patient-problem codes, the narrative reason-for-reoperation statement and FDA device-problem codes. This review creates a manual reference standard so that the team can measure:

1. agreement between two independent reviewers (Cohen's kappa), and
2. the sensitivity and positive predictive value of each automated method against the consensus labels.

The reference labels describe **what the report states**. They are not a clinical diagnosis, and they do not establish that the implant caused the event.

## 2. Materials

| File | Who opens it | Contents |
|---|---|---|
| `Reviewer_Worksheet_Asma.xlsx` | Asma only | 200 reports, narrative text, blank label columns |
| `Reviewer_Worksheet_Nazanin.xlsx` | Nazanin only | The same 200 reports in the same order, blank label columns |
| `blinded_review_dataset.csv` | Either reviewer | The same reports and narratives as the worksheets, in plain text (backup copy) |
| `automated_classification_key.csv` | **Not provided to reviewers.** Kept separately by the analysis lead until both worksheets are submitted | Machine-assigned labels, implant group, manufacturer and codes |
| `sampling_record.json` | Anyone | How the sample was drawn, including the random seed |

Each row has a study identifier (`REVIEW_ID`, R001 to R200). The worksheets do not show the MAUDE report number, implant group, manufacturer, problem codes or any automated label. The narrative is reproduced exactly as the FDA released it and has not been edited. Because the narratives often name the implant type or manufacturer, reviewers cannot be fully blinded to those details. Label only what the text describes, and do not let the implant type change your threshold for any label.

## 3. Procedure

1. Read this guide fully and label the 10 practice rows marked `PRACTICE` in the worksheet. These are not part of the 200 and are not scored. Discuss them together **before** starting the main sample, then do not discuss individual reports again until both of you have finished.
2. Label all 200 reports independently. Do not consult the other reviewer, the automated key or the MAUDE website.
3. Record a value in **every** label column: `Yes`, `No` or `Unclear`. Do not leave cells blank.
4. Use the `NOTES` column for the reason behind any `Unclear` label and for anything unusual.
5. Save the worksheet under its original name and send it to the analysis lead. Do not edit a worksheet after submitting it.
6. The analysis lead runs `code/08_validation_analysis.py`, which calculates agreement on the **original, unadjusted** labels.
7. The reviewers then meet to discuss every disagreement using this guide. Agreed labels are entered in `consensus_labels.csv`, with a short reason for each change.
8. Disagreements that cannot be settled go to the adjudicator, whose decision is final and recorded in the same file with the reason.

## 4. Label definitions

Assign each label independently. A report can receive several `Yes` labels.

### General rules (apply to every label)

| Situation | Label |
|---|---|
| The report states that the complication occurred in this patient or this device during the reported event. This includes the reason for explant or reoperation, imaging or surgical findings, and problems reported by the patient | **Yes** |
| The problem is reported by the patient or a third party and has not been confirmed by a clinician or the manufacturer. "Alleged" wording also counts | **Yes** (the study measures what reports describe) |
| The manufacturer's device evaluation could not confirm a problem that the reporter described | **Yes**, and add a note in `NOTES` |
| The word appears only in warning or labelling text ("rupture may occur at any time"), a list of possible risks, a literature citation or a general statement about implants | **No** |
| The statement is negated ("no evidence of rupture", "implant intact", "denied pain") | **No** |
| The complication happened with an earlier implant or surgery that is not part of this event | **No** |
| The text says the complication is possible, suspected, to be ruled out or unknown ("possible rupture", "unknown if ruptured") | **Unclear** |
| The narrative separates the two breasts and the complication affects only the other implant, which has its own report ("this record is for the left implant… right implant ruptured") | **Unclear**, and write "contralateral" in `NOTES` |
| The narrative is missing or too sparse to judge | **Unclear**, and write "insufficient text" in `NOTES` |

### Mechanical (device) labels

| Column | Yes when the report describes… | Examples that count | Examples that do not count |
|---|---|---|---|
| `RUPTURE` | A break, tear, hole or failure of the implant shell described as rupture, including intracapsular or extracapsular rupture, silent rupture found on imaging and a "ruptured" saline implant | "Reason for explant: rupture"; "MRI showed intracapsular rupture"; "implant found ruptured at surgery" | "Patient was informed that rupture can occur"; "no rupture noted" |
| `DEFLATION` | Loss of fill volume of the implant, described as deflation, the implant going flat, or loss of saline | "Reason for reoperation: deflation"; "right implant deflated" | "Implant was deflated intraoperatively for removal" (a surgical step, not a complication) |
| `LEAK` | Leakage of fill material, or gel bleed or gel diffusion, described without the words rupture or deflation | "Gel bleed observed"; "valve leak" | Leak named only in a warning |

A report can be `Yes` for both `RUPTURE` and `DEFLATION` (for example, a saline implant described as "ruptured and deflated").

### Biological (patient) labels

| Column | Yes when the report describes… | Examples that count | Examples that do not count |
|---|---|---|---|
| `CAPSULAR_CONTRACTURE` | Capsular contracture by name, or a Baker grade given for the event | "Baker grade III capsular contracture"; "reason for reoperation: capsular contracture" | "Capsule removed" with no mention of contracture; capsulectomy alone |
| `INFECTION` | An infection, cellulitis, abscess, or a positive culture treated as infection | "Patient developed an infection and the implant was removed" | "Antibiotics given prophylactically" |
| `PAIN` | Pain or discomfort in the breast, chest wall or axilla during the event | "Patient reported breast pain" | Pain mentioned only as a possible risk |
| `OTHER_LOCAL_BIOLOGICAL` | Seroma, hematoma or granuloma | "Late seroma was drained" | "Seroma" in a list of possible risks |

### Systemic label

| Column | Yes when the report describes… |
|---|---|
| `SYSTEMIC_SYMPTOMS` | Symptoms outside the breast attributed by the reporter to the implant, such as fatigue, joint pain, cognitive change, hair loss, headache, rash, autoimmune disease, anxiety, depression or sleep problems, including reports that use the term "breast implant illness" |

### Summary categories (calculated automatically)

These are **not** entered by reviewers. The analysis code derives them from the labels above:

* **Mechanical** = `Yes` for any of `RUPTURE`, `DEFLATION`, `LEAK`.
* **Biological** = `Yes` for any of `CAPSULAR_CONTRACTURE`, `INFECTION`, `PAIN`, `OTHER_LOCAL_BIOLOGICAL`.

A summary category is `Unclear` when no component is `Yes` and at least one component is `Unclear`. Otherwise it is `No`.

## 5. Ambiguous cases: worked guidance

1. **Reason statement versus the rest of the narrative.** Manufacturer narratives often contain a structured sentence such as "REASON FOR DEVICE EXPLANT AND/OR REOPERATION: RUPTURE." Treat it as a statement of the reported reason. Read the whole narrative as well, because other complications may be described elsewhere.
2. **Boilerplate.** Long paragraphs that restate the instructions for use, list known risks or cite publications are background text. Do not label from them.
3. **Several complications.** Label every complication described. A report stating "rupture and capsular contracture" is `Yes` for both.
4. **Explant without a stated reason.** If the only information is that the implant was removed or replaced, all complication labels are `No`, unless a reason is given. Record "no reason given" in `NOTES`.
5. **Patient preference or cosmetic reasons.** Size change, asymmetry, rippling or the patient's wish to remove the implant are not complications under these labels. Label `No` and note the reason.
6. **Conflicting statements.** If one part of the report states a complication and another part denies it, label `Unclear` and describe the conflict.
7. **Codes in the text.** Some narratives quote FDA problem codes. Base the label on the described event, not on the code wording.

## 6. Disagreement resolution

| Stage | Rule |
|---|---|
| Independent labelling | No discussion between reviewers. The original worksheets are kept unchanged. |
| Agreement analysis | Cohen's kappa and percentage agreement are calculated on the original labels before any discussion (`08_validation_analysis.py`). |
| Consensus meeting | Reviewers discuss each disagreement with reference to this guide and record the agreed label and reason in `consensus_labels.csv`. |
| Adjudication | Unresolved disagreements go to the adjudicator. The adjudicator sees both labels, both notes and the narrative, but not the automated label. |
| Guide changes | If a disagreement reveals a gap in this guide, record the proposed rule in `guide_change_log.md`. The new rule applies to the consensus stage only. Reviewers do not relabel the original worksheets. |

## 7. How the results will be used

* **Inter-rater agreement:** Cohen's kappa with a 95% confidence interval, and percentage agreement, for each label and for the Mechanical and Biological summaries, using the original independent labels.
* **Classification performance:** sensitivity, specificity, positive predictive value and negative predictive value for each automated method against the consensus labels. They are reported separately for each implant group with 95% Wilson intervals. Silicone reports make up 71% of the full dataset but half of the sample, so a simple pooled figure would over-represent saline reports. The combined figure for both groups is therefore weighted to the full dataset's group sizes, with a 95% stratified bootstrap interval.
* **Treatment of `Unclear`:** in the primary analysis, reports labelled `Unclear` for a given label in the consensus are excluded from that label's performance calculation. Two sensitivity analyses treat `Unclear` as `Yes` and as `No`.

No validation result will be reported until both worksheets and the consensus file are complete.
