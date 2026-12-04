# pass: dead_code
  first = 3
  copy = first
  right = 5
  sum = copy + right
  negative = -sum
  flag = negative < 0
  ifFalse flag goto end
  print negative
end:
  unused = 8
  ignored = !flag
