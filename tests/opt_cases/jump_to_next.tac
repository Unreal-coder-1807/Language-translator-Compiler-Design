# pass: branches
# changes: 3
  ifFalse true goto done
  ifFalse false goto next
next:
  print 1
  goto done
done:
  print 2
