# pass: simplification
  flag = false
  ifFalse flag goto alternate
  x = 4
  goto use
alternate:
  x = 5
use:
  x = x * 0
  print x
