"""Cross-check the frozen references offline. Never imported by the prompt builder."""
from math import trunc
from study_tasks import TASKS

coins = [0]
for amount in range(1,201):
    coins.append(1+min(coins[amount-c] for c in (1,3,4) if c<=amount))
primes = set(range(2,101))
for n in range(2,11):
    primes.difference_update(range(2*n,101,n))
squares = {i*i for i in range(15)}


def decimal(n):
    digits = [n%10]
    while n>=10:
        n //= 10
        digits.insert(0,n%10)
    return digits


def alternative(a,b):
    lo,hi = sorted((a,b))
    x,y = abs(a),abs(b)
    g,r = x,y
    while r:
        g,r = r,g%r
    digits = decimal(x)+decimal(y)
    rev = 0
    for d in reversed(decimal(x)):
        rev = 10*rev+d
    even = sum(i%2==0 for i in range(lo,hi+1))
    value = a%256
    for _ in range(y%8):
        value = (value*2)%256+value//128
    power = 1
    for _ in range(y):
        power = power*a%97
    days = sum((a+i)%7 in (5,6) for i in range(y%7))
    return dict(sum=b+a,distance=hi-lo,median=max(lo,min(0,hi)),gcd=g,
                floor=trunc(a/b)-int(a*b<0 and a%b!=0) if b else 0,
                mod=a-y*int((a/y).__floor__()) if y else 0,even=even,
                lcm=x*y//g if g else 0,circle=12-abs(abs(a-b)%24-12),
                square=int(a+b in squares),
                bits=sum(((a>>i)&1)!=((b>>i)&1) for i in range(8)),
                range_sum=sum(range(lo,hi+1)),digit_sum=sum(digits),
                distinct=sum(i in digits for i in range(10)),
                palindrome=int(all(d==digits[-i-1] for i,d in enumerate(digits))),
                reverse=rev+b,primes=sum(lo<=p<=hi for p in primes),
                divisors=sum(1+(d*d!=abs(a+b)) for d in range(1,15)
                             if d*d<=abs(a+b) and abs(a+b)%d==0),
                change=coins[hi-lo],power=power,rotate=value,
                clock=((a+int(b//60))%24)*60+b%60,
                grid=min(x,y)+abs(x-y),weekend=2*(y//7)+days)


if __name__=='__main__':
    count = 0
    for a in range(-100,101):
        for b in range(-100,101):
            expected = alternative(a,b)
            for name,(_,ref) in TASKS.items():
                if expected[name]!=ref(a,b):
                    raise ValueError((name,a,b))
                count += 1
    print(count,'values checked')

