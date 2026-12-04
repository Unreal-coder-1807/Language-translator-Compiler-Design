# pass: propagation
  i = 0
loop:
  more = i < 3
  ifFalse more goto end
  i = i + 1
  print i
  goto loop
end:
  print i
