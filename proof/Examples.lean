import Partition

def compositions : Nat → List (List Nat)
  | 0 => [[]]
  | 1 => [[1]]
  | n + 2 => (compositions (n+1)).flatMap fun ks =>
    match ks with
    | [] => []
    | k :: tail => [1 :: ks, (k+1) :: tail]

def main : IO Unit := do
  for n in [1:7] do
    for ks in compositions n ++ [[0,n], [n+1], [], [n,1]] do
      let result := Buckets.splitChecked ks (List.range n)
      let value := match result with
        | some bs => toString bs
        | none => "null"
      IO.println s!"{n}|{ks}|{value}"
