# pass: dead_code
  goto keep
  print 1
  unused = 2 / 0
  goto orphan
orphan:
  unused = 3
keep:
  print 4
  goto keep_print
  print 5
keep_print:
  print 6
