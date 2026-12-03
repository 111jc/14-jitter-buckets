import Std

namespace Buckets

/-- Apply positive group sizes to a frozen rank-independent parameter list. -/
def splitChecked (ks : List Nat) (xs : List α) : Option (List (List α)) :=
  match ks with
  | [] => if xs.isEmpty then some [] else none
  | k :: tail =>
    if k = 0 ∨ xs.length < k then none
    else (splitChecked tail (xs.drop k)).map (fun rest => xs.take k :: rest)

theorem ordered_coverage {ks : List Nat} {xs : List α} {bs : List (List α)}
    (h : splitChecked ks xs = some bs) : bs.flatten = xs := by
  induction ks generalizing xs bs with
  | nil =>
    cases xs <;> simp [splitChecked] at h
    subst bs
    rfl
  | cons k ks ih =>
    by_cases bad : k = 0 ∨ xs.length < k
    · simp [splitChecked, bad] at h
    · cases hr : splitChecked ks (xs.drop k) with
      | none => simp [splitChecked, bad, hr] at h
      | some rest =>
        simp [splitChecked, bad, hr] at h
        subst bs
        simp [ih hr]

theorem exact_sizes {ks : List Nat} {xs : List α} {bs : List (List α)}
    (h : splitChecked ks xs = some bs) : bs.map List.length = ks := by
  induction ks generalizing xs bs with
  | nil =>
    cases xs <;> simp [splitChecked] at h
    subst bs
    rfl
  | cons k ks ih =>
    by_cases bad : k = 0 ∨ xs.length < k
    · simp [splitChecked, bad] at h
    · cases hr : splitChecked ks (xs.drop k) with
      | none => simp [splitChecked, bad, hr] at h
      | some rest =>
        simp [splitChecked, bad, hr] at h
        subst bs
        have enough : k ≤ xs.length := by omega
        simp [ih hr, Nat.min_eq_left enough]

theorem each_once [BEq α] [LawfulBEq α] {ks : List Nat} {xs : List α}
    {bs : List (List α)} (h : splitChecked ks xs = some bs)
    (p : α) (one : xs.count p = 1) : bs.flatten.count p = 1 := by
  rw [ordered_coverage h, one]

#print axioms ordered_coverage
#print axioms exact_sizes
#print axioms each_once

end Buckets
