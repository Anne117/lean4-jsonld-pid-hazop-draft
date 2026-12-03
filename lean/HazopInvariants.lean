-- Structural model for P&ID + HAZOP coverage. No Mathlib.
namespace Hazop

structure Deviation where
  node : String
  guideWord : String
  cause : String
  consequence : String
  safeguard : String
  deriving DecidableEq, Repr

structure Model where
  nodes : List String
  deviations : List Deviation
  deriving Repr

/-- The node has at least one deviation row. -/
def covers (m : Model) (tag : String) : Bool :=
  m.deviations.any (fun d => d.node == tag)

/-- Every P&ID node is covered. -/
def covered (m : Model) : Bool :=
  m.nodes.all (fun t => covers m t)

/-- A deviation has cause, consequence and safeguard. -/
def complete (d : Deviation) : Bool :=
  !d.cause.isEmpty && !d.consequence.isEmpty && !d.safeguard.isEmpty

/-- Every deviation row is complete. -/
def allComplete (m : Model) : Bool :=
  m.deviations.all complete

/-- The full certificate. -/
def check (m : Model) : Bool :=
  covered m && allComplete m

theorem covered_of_check {m : Model} (h : check m = true) : covered m = true := by
  cases hc : covered m <;> cases ha : allComplete m <;>
    simp [check, hc, ha] at h ⊢

theorem complete_of_check {m : Model} (h : check m = true) : allComplete m = true := by
  cases hc : covered m <;> cases ha : allComplete m <;>
    simp [check, hc, ha] at h ⊢

/-- A checked model is fully covered and every row is complete. -/
theorem check_sound {m : Model} (h : check m = true) :
    covered m = true ∧ allComplete m = true :=
  ⟨covered_of_check h, complete_of_check h⟩

end Hazop
