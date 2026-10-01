---------------------------- MODULE AcmRecording ----------------------------
(***************************************************************************)
(* Recording of the ACM calls of the HealDB V1 NLP pipeline (TR-02; F1     *)
(* §4.5 and §4.7; extract_diseases_from_indications.py at 405a10c).        *)
(*                                                                         *)
(* A run is a sequence of phases. A phase selects some medications (the id *)
(* filter of the SELECT), applies or not the 10,000-character cut, and     *)
(* calls the ACM once per selected medication. Two medications stand for   *)
(* the two classes of long texts in F1: "L" is over the limit from the     *)
(* start (the 18 ids of phase 2); "R" had its indication redone between    *)
(* the dumps and only then went over the limit (3205 and 4139, phase 3).   *)
(* An uncut text over the limit makes the call fail. With Transient = TRUE *)
(* any other call may fail too.                                            *)
(*                                                                         *)
(* Policy "V1" is the code at 405a10c: a response is upserted into         *)
(* api_response keyed by the medication (ON DUPLICATE KEY UPDATE) and a    *)
(* failure is printed and skipped (except ... continue). Policy "APPEND"   *)
(* is the requirement of protocol v0.2, §6.5 and §9.3: every attempt is a  *)
(* record of its own, failures included.                                   *)
(*                                                                         *)
(* `hist` is a ghost variable: the true sequence of attempts, which the    *)
(* model sees and the database does not.                                   *)
(*                                                                         *)
(* "No error has been found" means: none among the states reachable with   *)
(* the constants of the .cfg file. It is not a proof for other constants.  *)
(***************************************************************************)
EXTENDS Naturals, Sequences

CONSTANTS MaxPhase, Policy, Transient

ASSUME MaxPhase \in Nat /\ Policy \in {"V1", "APPEND"} /\ Transient \in BOOLEAN

Meds == {"L", "R"}
IsLong(m, v) == m = "L" \/ (m = "R" /\ v = 1)   \* v: version of the translation

Attempt(m, p, v, c, ok) == [med |-> m, phase |-> p, tv |-> v, cut |-> c, ok |-> ok]
None == Attempt("none", 0, 0, FALSE, FALSE)

VARIABLES phase, cut, pending, tv, api, log, hist
vars == <<phase, cut, pending, tv, api, log, hist>>

Init ==
  /\ phase = 0
  /\ cut = FALSE
  /\ pending = {}
  /\ tv = [m \in Meds |-> 0]
  /\ api = [m \in Meds |-> None]
  /\ log = <<>>
  /\ hist = <<>>

\* The next phase: an id filter S (possibly none of the two modelled medications) and the cut.
StartPhase(S, c) ==
  /\ pending = {}
  /\ phase < MaxPhase
  /\ phase' = phase + 1
  /\ pending' = S
  /\ cut' = c
  /\ UNCHANGED <<tv, api, log, hist>>

\* The indication of R is redone between two phases (F1 §4.7).
Redo ==
  /\ pending = {}
  /\ tv["R"] = 0
  /\ tv' = [tv EXCEPT !["R"] = 1]
  /\ UNCHANGED <<phase, cut, pending, api, log, hist>>

\* One call of infer_icd10_cm and what the policy records.
Call(m, ok) ==
  /\ m \in pending
  /\ IF IsLong(m, tv[m]) /\ ~cut THEN ~ok ELSE (ok \/ Transient)
  /\ LET e == Attempt(m, phase, tv[m], cut, ok) IN
       /\ hist' = Append(hist, e)
       /\ IF Policy = "V1"
            THEN /\ api' = IF ok THEN [api EXCEPT ![m] = e] ELSE api
                 /\ UNCHANGED log
            ELSE /\ log' = Append(log, e)
                 /\ UNCHANGED api
  /\ pending' = pending \ {m}
  /\ UNCHANGED <<phase, cut, tv>>

AnyCall == \E m \in Meds, ok \in BOOLEAN : Call(m, ok)

Next ==
  \/ \E S \in SUBSET Meds, c \in BOOLEAN : StartPhase(S, c)
  \/ Redo
  \/ AnyCall

Spec == Init /\ [][Next]_vars
FairSpec == Spec /\ WF_vars(AnyCall)

TypeOK ==
  /\ phase \in 0..MaxPhase
  /\ pending \subseteq Meds
  /\ tv \in [Meds -> {0, 1}]
  /\ Len(hist) <= 2 * MaxPhase

----------------------------------------------------------------------------
\* The attempt hist[i] is in the database: the stored row (V1) or its own event (APPEND).
RecordedAt(i) ==
  IF Policy = "V1" THEN api[hist[i].med] = hist[i]
  ELSE i \in DOMAIN log /\ log[i] = hist[i]

\* TLA-ACM-01: every failed attempt leaves a record.
FailuresRecorded == \A i \in DOMAIN hist : ~hist[i].ok => RecordedAt(i)

\* TLA-ACM-02: a response, once stored, is not replaced by a later one.
ResponsesKept == \A i \in DOMAIN hist : hist[i].ok => RecordedAt(i)

\* TLA-ACM-03: every selected medication is eventually attempted, and the attempt recorded.
AttemptsRecorded ==
  \A m \in Meds, p \in 1..MaxPhase :
    (m \in pending /\ phase = p) ~>
      (\E i \in DOMAIN hist : hist[i].med = m /\ hist[i].phase = p /\ RecordedAt(i))

----------------------------------------------------------------------------
\* Witnesses: invariants that TLC is expected to violate, each violation being a behaviour
\* that shows a property above is not vacuous, or a scenario of F1 that the model admits.

\* A call fails.
NoFailure == \A i \in DOMAIN hist : hist[i].ok

\* A medication is answered twice.
NoSecondResponse ==
  ~\E i, j \in DOMAIN hist : i < j /\ hist[i].med = hist[j].med /\ hist[i].ok /\ hist[j].ok

\* TLA-ACM-04. The api_response F1 observes for the two classes: L answered in phase 2 and R
\* in phase 3 after the redo, both with the cut.
ObservedTable ==
  api = [m \in Meds |-> IF m = "L" THEN Attempt("L", 2, 0, TRUE, TRUE)
                                   ELSE Attempt("R", 3, 1, TRUE, TRUE)]

\* The reading of F1 §4.5 and §4.7: in phase 1, without the cut, L failed and R was answered
\* with the old translation.
F1Reading ==
  /\ \E i \in DOMAIN hist : hist[i] = Attempt("L", 1, 0, FALSE, FALSE)
  /\ \E i \in DOMAIN hist : hist[i] = Attempt("R", 1, 0, FALSE, TRUE)

\* An alternative: the stored rows are the only attempts.
OnlyStoredAttempts == \A i \in DOMAIN hist : RecordedAt(i)

NotReachedByF1Reading == ~(ObservedTable /\ F1Reading)
NotReachedByOnlyStoredAttempts == ~(ObservedTable /\ OnlyStoredAttempts)
=============================================================================
