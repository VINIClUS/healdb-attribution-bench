---------------------------- MODULE DerivedTables ----------------------------
(***************************************************************************)
(* Derived tables of the HealDB V1 NLP pipeline and their publication      *)
(* (TR-02; F1 §3.3 and §5; process_disease_data_json.py and                *)
(* link_medications_with_diseases.py at 405a10c; main_nlp_extraction.py at *)
(* 405a10c and c5b0db1).                                                   *)
(*                                                                         *)
(* api[m] is the version of the stored ACM response of medication m: a     *)
(* call stores the first one or replaces it (upsert). Process empties      *)
(* entity and trait (TRUNCATE, DELETE) and rebuilds them from every stored *)
(* response. Link INSERTs one md row per medication with entity rows, with *)
(* ids from the AUTO_INCREMENT counter and no cleanup of md. Publish takes *)
(* the snapshot (the dump) and ends the behaviour.                         *)
(*                                                                         *)
(* Orchestration "MANUAL": stages run one at a time, in any order (at      *)
(* 405a10c main_nlp_extraction.py runs only link, the other stages are     *)
(* commented out). "PIPELINE": a run is calls, then process, then link, as *)
(* c5b0db1 chains them, and publication happens between runs.              *)
(* Cleanup: what is done to md right before a link. "NONE" (the code),     *)
(* "TRUNCATE" (empties md and resets the counter), "DELETE" (empties md,   *)
(* keeps the counter), or "ANY" of the three. The counter follows the      *)
(* documented InnoDB behaviour; values consumed by failed inserts are not  *)
(* modelled.                                                               *)
(*                                                                         *)
(* "No error has been found" means: none among the states reachable with   *)
(* the constants of the .cfg file. It is not a proof for other constants.  *)
(***************************************************************************)
EXTENDS Integers, Sequences

CONSTANTS MaxVersion, MaxLinks, Orchestration, Cleanup

ASSUME /\ MaxVersion \in Nat /\ MaxLinks \in Nat
       /\ Orchestration \in {"MANUAL", "PIPELINE"}
       /\ Cleanup \in {"NONE", "TRUNCATE", "DELETE", "ANY"}

Meds == <<"a", "b">>                 \* link reads entity in this order
MedSet == {Meds[i] : i \in DOMAIN Meds}
NoRows == -1                         \* no stored response, or no entity rows
Cleanups == IF Cleanup = "ANY" THEN {"NONE", "TRUNCATE", "DELETE"} ELSE {Cleanup}
Manual == Orchestration = "MANUAL"

VARIABLES api, entity, md, next, stage, effLinks, lastCleanup, snap, published
vars == <<api, entity, md, next, stage, effLinks, lastCleanup, snap, published>>

Init ==
  /\ api = [m \in MedSet |-> NoRows]
  /\ entity = [m \in MedSet |-> NoRows]
  /\ md = <<>>
  /\ next = 1
  /\ stage = "idle"
  /\ effLinks = 0                    \* link runs that inserted at least one row
  /\ lastCleanup = "NONE"            \* cleanup done before the last of those runs
  /\ snap = [api |-> api, entity |-> entity, md |-> md]
  /\ published = FALSE

\* PIPELINE: a run starts.
StartRun ==
  /\ ~published /\ ~Manual /\ stage = "idle"
  /\ stage' = "calls"
  /\ UNCHANGED <<api, entity, md, next, effLinks, lastCleanup, snap, published>>

\* A call of the ACM for m: the first response, or an upsert over the previous one.
Call(m) ==
  /\ ~published
  /\ Manual \/ stage = "calls"
  /\ api[m] < MaxVersion
  /\ api' = [api EXCEPT ![m] = @ + 1]
  /\ UNCHANGED <<entity, md, next, stage, effLinks, lastCleanup, snap, published>>

\* process_disease_data_json: entity and trait rebuilt from every stored response.
Process ==
  /\ ~published
  /\ Manual \/ stage = "calls"
  /\ entity' = api
  /\ stage' = IF Manual THEN stage ELSE "link"
  /\ UNCHANGED <<api, md, next, effLinks, lastCleanup, snap, published>>

\* link_medications_with_diseases, after cleanup c of md.
Link(c) ==
  /\ ~published
  /\ Manual \/ stage = "link"
  /\ effLinks < MaxLinks
  /\ LET base == IF c = "NONE" THEN md ELSE <<>>
         start == IF c = "TRUNCATE" THEN 1 ELSE next
         new == SelectSeq(Meds, LAMBDA m : entity[m] # NoRows)
         rows == [i \in 1..Len(new) |-> [id |-> start + i - 1, med |-> new[i], v |-> entity[new[i]]]]
     IN /\ md' = base \o rows
        /\ next' = start + Len(rows)
        /\ effLinks' = IF rows = <<>> THEN effLinks ELSE effLinks + 1
        /\ lastCleanup' = IF rows = <<>> THEN lastCleanup ELSE c
  /\ stage' = IF Manual THEN stage ELSE "idle"
  /\ UNCHANGED <<api, entity, snap, published>>

\* The dump: what is published. Nothing happens afterwards.
Publish ==
  /\ ~published
  /\ Manual \/ stage = "idle"
  /\ snap' = [api |-> api, entity |-> entity, md |-> md]
  /\ published' = TRUE
  /\ UNCHANGED <<api, entity, md, next, stage, effLinks, lastCleanup>>

Next ==
  \/ StartRun
  \/ \E m \in MedSet : Call(m)
  \/ Process
  \/ \E c \in Cleanups : Link(c)
  \/ Publish

Spec == Init /\ [][Next]_vars

TypeOK ==
  /\ api \in [MedSet -> {NoRows} \cup 0..MaxVersion]
  /\ entity \in [MedSet -> {NoRows} \cup 0..MaxVersion]
  /\ next \in 1..(1 + Len(Meds) * MaxLinks)
  /\ Len(md) <= Len(Meds) * MaxLinks

----------------------------------------------------------------------------
NoDup(rows) == \A i, j \in DOMAIN rows : i # j => rows[i].med # rows[j].med

\* A snapshot whose derived tables come from the stored responses it contains.
Fresh(s) ==
  /\ s.entity = s.api
  /\ \A i \in DOMAIN s.md : s.md[i].v = s.entity[s.md[i].med]
  /\ \A m \in MedSet : s.entity[m] # NoRows => \E i \in DOMAIN s.md : s.md[i].med = m
  /\ NoDup(s.md)

\* TLA-DER-01: what is published is fresh.
PublishedFresh == published => Fresh(snap)

\* TLA-DER-02: md never holds two rows for the same pair.
NoDuplicateRows == NoDup(md)

\* TLA-DER-03. What the V1 snapshot shows of md: ids 1..n and no duplicated pair.
Observed == md # <<>> /\ NoDup(md) /\ {md[i].id : i \in DOMAIN md} = 1..Len(md)

ObservedExplained == Observed => (effLinks = 1 \/ lastCleanup = "TRUNCATE")
ObservedImpliesSingleLink == Observed => effLinks = 1
ObservedImpliesTruncate == Observed => lastCleanup = "TRUNCATE"

\* Witness for TLA-DER-01: a published snapshot whose entity covers every medication and yet
\* lags a response, as a phase run after process would leave it.
NoStaleAfterProcess ==
  ~(published /\ (\A m \in MedSet : snap.entity[m] # NoRows) /\ snap.entity # snap.api)

\* Witness for TLA-DER-01: a snapshot published after two link runs that inserted rows.
NoPublicationAfterRelink == ~(published /\ effLinks >= 2)
=============================================================================
