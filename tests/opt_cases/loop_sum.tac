# pass: optimize
  i = 0
  sum = 0
start:
  more = i < 5
  ifFalse more goto done
  sum = sum + i
  i = i + 1
  goto start
done:
  print sum
