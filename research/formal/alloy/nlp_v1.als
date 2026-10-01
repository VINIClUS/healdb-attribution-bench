module nlp_v1

/*
 * Post-ACM steps of the HealDB V1 NLP pipeline (TR-02; F1 §2.2-2.3, §6.1; code at 405a10c).
 *
 * Part 1 (ALS-NLP-01, ALS-NLP-02). `link_medications_with_diseases` applies, to each aggregated
 * (medication, ICD-10-CM code) row of `entity`, a hierarchy gate (lines 111-132) and rule filters
 * (trait veto, HYPOTHETICAL above 0.65, scores below 0.6, valid_trait; lines 135-148). F1 reads
 * `hd_medication_disease_extend` as the same filters without the gate. Every one of these is a
 * per-pair predicate. F1 §2.6 describes the V2 `cutoff_audit` as keeping one concept per entity, the
 * best scored one: a selection that depends on which other candidates survive. Step `Top1` models such
 * a selection at any position of the sequence (habench.pipeline.catalog applies it first, as `sel`).
 *
 * Part 2 (ALS-NLP-03). `process_disease_data_json` writes `entity` with INSERT ... ON DUPLICATE KEY
 * UPDATE keyed by (medication, code): the last occurrence of a pair in the response wins, and the
 * entity's Attributes array is stored as JSON text (`ds_attributes`). Scores are abstracted to two
 * levels around the 0.6 threshold of line 141; every other filter is left out of Part 2.
 *
 * A check that finds no counterexample means: none within the scopes of its command. It is not a
 * proof for unbounded inputs, and the model abstracts values, columns and the other filters.
 */

------------------------------------------------------------------------------------------------
-- Part 1: order of the link filters

sig Pair {}                         -- aggregated (medication, code) row of `entity`

-- Ranking of the concepts, smaller is better: abstracts the concept scores of an entity. A declared
-- strict total order instead of util/ordering, which would force an exact scope on Pair.
one sig Rank { outranks: Pair -> Pair }
fact StrictTotalOrder {
  no iden & Rank.outranks
  Rank.outranks.(Rank.outranks) in Rank.outranks
  all disj p, q: Pair | p -> q in Rank.outranks or q -> p in Rank.outranks
}

sig Entity { cands: some Pair }     -- an ACM entity (a span) and its ranked ICD-10-CM concepts
fact EveryPairHasAnEntity { Pair in Entity.cands }

abstract sig Step { drops: set Pair }   -- for a per-pair filter, the pairs it discards
one sig Gate extends Step {}            -- code absent from the WHO hierarchy (category fallback included)
sig RuleFilter extends Step {}          -- any of the rule filters
one sig Top1 extends Step {}            -- selection of the best surviving concept per entity
fact { no Top1.drops }

fun best[e: Entity, s: set Pair]: lone Pair { { p: e.cands & s | no (e.cands & s).(Rank.outranks) & p } }
fun keepBest[s: set Pair]: set Pair { { p: s | some e: Entity | p = best[e, s] } }
fun apply[st: Step, s: set Pair]: set Pair { (st = Top1) => keepBest[s] else (s - st.drops) }

sig Snap { elems: set Pair }            -- an intermediate set of pairs

sig Run {                               -- one execution order of distinct steps
  order: seq Step,
  snaps: seq Snap
}
fact RunSemantics {
  all r: Run {
    not r.order.hasDups
    #r.snaps = (#r.order).add[1]
    r.snaps.first.elems = Pair
    all i: r.order.inds | r.snaps[i.add[1]].elems = apply[r.order[i], r.snaps[i].elems]
  }
}
fun final[r: Run]: set Pair { r.snaps.last.elems }
fun used[r: Run]: set Step { r.order.elems }
pred perPair[r: Run] { Top1 not in used[r] }
pred sameSteps[r1, r2: Run] { used[r1] = used[r2] }

-- ALS-NLP-01: with per-pair filters the final set does not depend on the order of the steps ...
assert FinalSetOrderIndependent {
  all r1, r2: Run | sameSteps[r1, r2] and perPair[r1] implies final[r1] = final[r2]
}
-- ... and in particular md (gate + rules) is extend (the same steps, in the same order, without the
-- gate) minus the pairs the gate drops.
pred withoutGate[md, ext: Run] {
  Gate in used[md]
  ext.order = md.order.delete[md.order.idxOf[Gate]]
}
assert MdIsExtendMinusGate {
  all md, ext: Run | perPair[md] and withoutGate[md, ext] implies final[md] = final[ext] - Gate.drops
}
-- Mutant for ALS-NLP-01: allow the per-entity selection Top1 among the steps (expected counterexample:
-- when the selection follows the gate, removing the gate changes which concept is kept).
assert MdIsExtendMinusGateWithTop1 {
  all md, ext: Run | withoutGate[md, ext] implies final[md] = final[ext] - Gate.drops
}
-- With the selection before every other step (as the `sel` factor of habench.pipeline.catalog applies
-- it), the relation holds again: the selection then acts on the initial set only.
assert MdIsExtendMinusGateTop1First {
  all md, ext: Run | withoutGate[md, ext] and md.order.first = Top1 implies final[md] = final[ext] - Gate.drops
}

-- ALS-NLP-02: the sizes after each step do depend on the order (expected counterexample). This is
-- why F1 §2.3 calls the intermediate counts of the md and extend funnels not comparable.
assert IntermediateSizesOrderIndependent {
  all r1, r2: Run | sameSteps[r1, r2] and perPair[r1] implies
    (all i: r1.snaps.inds | #r1.snaps[i].elems = #r2.snaps[i].elems)
}

run WitnessFilters {
  some md, ext: Run | perPair[md] and withoutGate[md, ext] and #md.order = 3
    and some final[md] and final[md] != final[ext]
} for 4 but 8 Snap, 2 Run, 4 seq, 4 int
run WitnessReorder {
  some r1, r2: Run | sameSteps[r1, r2] and perPair[r1] and r1.order != r2.order and #r1.order = 3
} for 4 but 8 Snap, 2 Run, 4 seq, 4 int

check FinalSetOrderIndependent for 4 but 8 Snap, 2 Run, 4 seq, 4 int
check FinalSetOrderIndependent_5 { all r1, r2: Run | sameSteps[r1, r2] and perPair[r1] implies final[r1] = final[r2] }
  for 5 but 10 Snap, 2 Run, 4 seq, 4 int
check MdIsExtendMinusGate for 4 but 8 Snap, 2 Run, 4 seq, 4 int
check MdIsExtendMinusGate_5 { all md, ext: Run | perPair[md] and withoutGate[md, ext] implies final[md] = final[ext] - Gate.drops }
  for 5 but 10 Snap, 2 Run, 4 seq, 4 int
check MdIsExtendMinusGateWithTop1 for 4 but 8 Snap, 2 Run, 4 seq, 4 int
check MdIsExtendMinusGateTop1First for 4 but 8 Snap, 2 Run, 4 seq, 4 int
check IntermediateSizesOrderIndependent for 3 but 8 Snap, 2 Run, 4 seq, 4 int

------------------------------------------------------------------------------------------------
-- Part 2: the last occurrence of a pair wins (ALS-NLP-03)

abstract sig Level {}
one sig Below, AtLeast extends Level {}   -- concept score relative to 0.6 (line 141)

sig Attr {}
sig Occ { pair: one Pair, level: one Level, attrs: seq Attr }   -- one (entity, concept) occurrence
sig Resp { occs: seq Occ }                                      -- the ACM response, in array order

fun stored[r: Resp, p: Pair]: lone Occ {                        -- upsert: the last occurrence of p
  { o: Occ | some i: r.occs.inds | r.occs[i] = o and o.pair = p
             and no j: r.occs.inds | j > i and r.occs[j].pair = p }
}
pred inMd[r: Resp, p: Pair] { stored[r, p].level = AtLeast }   -- md decision, other filters abstracted

-- r2 lists the same occurrences as r1, in another order (Entities array reordered)
pred entitiesReordered[r1, r2: Resp] {
  #r1.occs = #r2.occs
  all o: Occ | #r1.occs.o = #r2.occs.o
}
-- r2 differs from r1 only by the order of each occurrence's Attributes array
pred attrsReordered[r1, r2: Resp] {
  #r1.occs = #r2.occs
  all i: r1.occs.inds | let o1 = r1.occs[i], o2 = r2.occs[i] {
    o1.pair = o2.pair and o1.level = o2.level
    #o1.attrs = #o2.attrs
    all a: Attr | #o1.attrs.a = #o2.attrs.a
  }
}
pred consistentScores[r: Resp] {
  all o1, o2: r.occs.elems | o1.pair = o2.pair implies o1.level = o2.level
}

-- Expected counterexample: sorting the Entities array can change which score is stored, and the md decision.
assert EntityOrderPreservesDecision {
  all r1, r2: Resp | entitiesReordered[r1, r2] implies (all p: Pair | inMd[r1, p] iff inMd[r2, p])
}
-- Control: when every occurrence of a pair carries the same score, the order is harmless.
assert ConsistentScoresOrderInvariant {
  all r1, r2: Resp | entitiesReordered[r1, r2] and consistentScores[r1]
    implies (all p: Pair | inMd[r1, p] iff inMd[r2, p])
}
-- Reordering Attributes never changes the md decision ...
assert AttrOrderPreservesDecision {
  all r1, r2: Resp | attrsReordered[r1, r2] implies (all p: Pair | inMd[r1, p] iff inMd[r2, p])
}
-- ... but it does change the stored `ds_attributes` text (expected counterexample).
assert AttrOrderPreservesStoredRow {
  all r1, r2: Resp | attrsReordered[r1, r2] implies (all p: Pair | stored[r1, p].attrs = stored[r2, p].attrs)
}

-- F1 §6.1: with the indication sent twice, the copy's occurrences come last and win the upsert.
pred duplicated[r1, r2: Resp] {
  #r2.occs = (#r1.occs).mul[2]
  all i: r1.occs.inds {
    r2.occs[i] = r1.occs[i]
    r2.occs[i.add[#r1.occs]].pair = r1.occs[i].pair
  }
}
run WitnessDuplicationChangesDecision {
  some r1, r2: Resp, p: Pair | duplicated[r1, r2] and inMd[r1, p] and not inMd[r2, p]
} for 3 but 2 Resp, 4 seq, 5 int

run WitnessReorderedEntities {
  some r1, r2: Resp | entitiesReordered[r1, r2] and consistentScores[r1] and r1.occs != r2.occs
    and some disj o1, o2: r1.occs.elems | o1.pair = o2.pair
} for 4 but 2 Resp, 4 seq, 5 int
run WitnessReorderedAttrs {
  some r1, r2: Resp | attrsReordered[r1, r2] and r1.occs != r2.occs
} for 4 but 2 Resp, 4 seq, 5 int

check EntityOrderPreservesDecision for 3 but 2 Resp, 3 seq, 4 int
check ConsistentScoresOrderInvariant for 4 but 2 Resp, 4 seq, 5 int
check AttrOrderPreservesDecision for 4 but 2 Resp, 4 seq, 5 int
check AttrOrderPreservesStoredRow for 3 but 2 Resp, 3 seq, 4 int
