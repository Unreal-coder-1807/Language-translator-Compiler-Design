# pass: propagation
  flag = false
  x = 1
  ifFalse flag goto alternate
  x = 2
  goto done
  print x
alternate:
  x = 3
done:
  print x
