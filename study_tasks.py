import math
import compare

HEAD = ''.join('#include <'+h+'>\n' for h in 'algorithm cmath cstdlib numeric utility vector set string array bitset'.split())
MODEL = 'qwen2.5-coder:3b'
TASKS = dict(compare.TASKS)
def digits(a,b):
    return str(abs(a))+str(abs(b))
def prime(n):
    return n>=2 and all(n%d for d in range(2,math.isqrt(n)+1))
TASKS.update({
    'digit_sum': ('Sum the decimal digits of abs(a) and abs(b) together.',lambda a,b:sum(map(int,digits(a,b)))),
    'distinct': ('Count distinct decimal digits in abs(a) and abs(b) taken together. Zero has digit 0.',lambda a,b:len(set(digits(a,b)))),
    'palindrome': ('Return 1 if the decimal string of abs(a) followed by that of abs(b) is a palindrome, otherwise 0.',lambda a,b:int(digits(a,b)==digits(a,b)[::-1])),
    'reverse': ('Reverse decimal digits of abs(a), discard leading zeros, then add signed b.',lambda a,b:int(str(abs(a))[::-1])+b),
    'primes': ('Count primes in the inclusive interval between a and b, either order. Primes start at 2.',lambda a,b:sum(prime(n) for n in range(min(a,b),max(a,b)+1))),
    'divisors': ('Count positive divisors of abs(a+b). Return 0 for zero.',lambda a,b:sum((a+b)%d==0 for d in range(1,abs(a+b)+1))),
    'change': ('Minimum number of coins of values 1, 3 and 4 needed for amount abs(a-b). Unlimited supply.',lambda a,b:2 if abs(a-b)==2 else (abs(a-b)+3)//4),
    'power': ('Compute a raised to abs(b) modulo 97. Return a nonnegative residue. Define 0^0 as 1.',lambda a,b:pow(a,abs(b),97)),
    'rotate': ('Rotate the low 8 bits of a left by abs(b) positions cyclically. Return an unsigned value 0..255.',lambda a,b:((a&255)*257>>(8-abs(b)%8))&255),
    'clock': ('Starting at midnight, move a hours and b minutes, possibly backwards. Return minutes since midnight in 0..1439.',lambda a,b:(60*a+b)%1440),
    'grid': ('Minimum moves from (0,0) to (a,b) if one move is one unit horizontally, vertically or diagonally.',lambda a,b:max(abs(a),abs(b))),
    'weekend': ('Count Saturdays and Sundays in abs(b) consecutive days starting with day a inclusive. Day 0 is Monday. Negative days allowed.',lambda a,b:sum(d%7>=5 for d in range(a,a+abs(b))))
})
