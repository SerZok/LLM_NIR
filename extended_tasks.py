"""Frozen task catalogue. Each new reference has a separately computed check."""
import calendar
import datetime as dt
import math as m
import random
from functools import lru_cache

from oracle import PAIRS
from study_tasks import TASKS as PILOT

CATEGORIES = ['Арифметика','Теория чисел','Условная логика','Циклы и последовательности',
              'Цифры','Битовые операции','Комбинаторика','Геометрия и координаты',
              'Время и календарь','Комбинированные алгоритмы']
LEVELS = ['Простой','Средний','Сложный']
TASKS = {}
META = {}
CHECK = {}


def add(name,level,pair,text=None,ref=None,alt=None):
    if name in TASKS:
        raise ValueError(name)
    if ref is None:
        text,ref = PILOT[name]
    else:
        CHECK[name] = alt
    TASKS[name] = text,ref
    rng = random.Random('nir100/'+name)
    pairs = list(dict.fromkeys(PAIRS+[pair,pair[::-1],(-pair[0],pair[1]),(0,0),
                            (0,100),(-100,0),(50,50),(-1,100),(100,-1),(10,10),
                            (31,32),(8,0),(0,9),(64,8),(29,2),(4,7),(99,100)]))
    while len(pairs)<100:
        p = rng.randint(-100,100),rng.randint(-100,100)
        if p not in pairs:
            pairs.append(p)
    META[name] = dict(category=CATEGORIES[group],level=LEVELS[level-1],
                      cohort='Пилот' if name in PILOT else 'Новые',text=text,pairs=pairs)


def ds(n):
    return [int(c) for c in str(abs(n))]


def digits(n):
    n = abs(n)
    out = [n%10]
    while n>=10:
        n //= 10
        out.append(n%10)
    return out


def prime(n):
    return n>=2 and all(n%d for d in range(2,m.isqrt(n)+1))


PRIMES = {n for n in range(2,202) if sum(n%d==0 for d in range(1,n+1))==2}


@lru_cache(None)
def fib(n):
    return n if n<2 else (fib(n-1)+fib(n-2))%10007


def iterative(n):
    x,y = 0,1
    for _ in range(n):
        x,y = y,(x+y)%10007
    return x


def steps(n):
    k = 0
    while n>1:
        n = n//2 if n%2==0 else 3*n+1
        k += 1
    return k


@lru_cache(None)
def recursive(n):
    return 0 if n<=1 else 1+recursive(3*n+1 if n%2 else n//2)


def euclid(a,b):
    if not b:
        return 0
    return 1+euclid(b,a%b)


def divisions(a,b):
    k = 0
    while b:
        a,b = b,a-(a//b)*b
        k += 1
    return k


group = 0
add('sum',1,(90,85))
add('distance',1,(-99,99))
add('floor',2,(-11,4))
add('mod',2,(-11,-4))
add('mean',1,(-5,4),'Return (a+b)/2 rounded toward zero.',lambda a,b:int((a+b)/2),lambda a,b:(a+b)//2+int(a+b<0 and (a+b)%2))
add('ceil',2,(11,-4),'Return the mathematical ceiling of a/b, or 0 if b=0.',lambda a,b:m.ceil(a/b) if b else 0,lambda a,b:-((-a)//b) if b else 0)
add('percent',2,(-3,50),'Round a*b/100 to nearest integer, ties away from zero.',lambda a,b:(1 if a*b>=0 else -1)*((abs(a*b)+50)//100),lambda a,b:m.floor(a*b/100+.5) if a*b>=0 else m.ceil(a*b/100-.5))
add('fraction',2,(-18,-24),'Return the signed numerator of a/b in lowest terms with positive denominator. Return 0 for b=0.',lambda a,b:a*(1 if b>0 else -1)//m.gcd(a,b) if b else 0,lambda a,b:__import__('fractions').Fraction(a,b).numerator if b else 0)
add('polynomial',1,(3,-3),'Return a cubed plus b cubed.',lambda a,b:a**3+b**3,lambda a,b:(a+b)*(a*a-a*b+b*b))
add('multiple',3,(-9,6),'Nearest multiple of abs(b) to a, ties choose the smaller integer. Return 0 for b=0.',lambda a,b:((2*a+abs(b)-1)//(2*abs(b)))*abs(b) if b else 0,lambda a,b:min((k*abs(b) for k in (a//abs(b),a//abs(b)+1)),key=lambda n:(abs(a-n),n)) if b else 0)

group = 1
add('gcd',2,(34,55))
add('lcm',2,(14,21))
add('primes',3,(47,53))
add('divisors',2,(25,24))
add('square',2,(81,-17))
add('totient',3,(17,19),'For n=abs(a-b) count integers 1..n coprime to n. Return 0 for n=0.',lambda a,b:sum(m.gcd(i,abs(a-b))==1 for i in range(1,abs(a-b)+1)),lambda a,b:int(abs(a-b)*m.prod(1-1/p for p in PRIMES if (a-b)%p==0)+.5))
add('factor_count',2,(45,15),'Number of distinct prime factors of abs(a+b), 0 for values below 2.',lambda a,b:sum((a+b)%p==0 for p in PRIMES) if a+b else 0,lambda a,b:sum(prime(i) and (a+b)%i==0 for i in range(2,abs(a+b)+1)))
add('next_prime',2,(47,50),'Smallest prime strictly greater than max(a,b).',lambda a,b:min(p for p in PRIMES if p>max(a,b)),lambda a,b:next(i for i in range(max(a,b)+1,102) if prime(i)))
add('inverse',3,(3,11),'Least nonnegative modular inverse of a modulo abs(b), or -1 if abs(b)<2 or no inverse exists.',lambda a,b:pow(a,-1,abs(b)) if abs(b)>1 and m.gcd(a,b)==1 else -1,lambda a,b:next((i for i in range(abs(b)) if (a*i)%abs(b)==1),-1))
add('abundant',2,(6,6),'Return 1 if abs(a+b) is positive and its proper positive divisors sum to more than itself, else 0.',lambda a,b:int(sum(i for i in range(1,abs(a+b)) if (a+b)%i==0)>abs(a+b)),lambda a,b:int(sum(i for i in range(1,abs(a+b)//2+1) if abs(a+b)//i*i==abs(a+b))>abs(a+b)))

group = 2
add('median',1,(-3,5))
add('signs',1,(0,5),'Return 1 if a and b have strictly opposite signs, otherwise 0.',lambda a,b:int(a*b<0),lambda a,b:int(min(a,b)<0<max(a,b)))
add('clip',1,(5,-3),'Clamp a to the closed interval [-abs(b),abs(b)].',lambda a,b:max(-abs(b),min(a,abs(b))),lambda a,b:a if abs(a)<=abs(b) else abs(b)*(1 if a>0 else -1))
add('grade',2,(59,60),'Return -1 if either score is outside 0..100. Otherwise return 2 if both are at least 80, 1 if their average is at least 60, else 0.',lambda a,b:-1 if min(a,b)<0 or max(a,b)>100 else 2 if min(a,b)>=80 else int(a+b>=120),lambda a,b:int(a+b>=120)+int(a>=80 and b>=80) if 0<=a<=100 and 0<=b<=100 else -1)
add('roots',2,(6,9),'Number of distinct real roots of x*x+a*x+b=0.',lambda a,b:int(a*a>=4*b)+int(a*a>4*b),lambda a,b:1 if (a/2)**2==b else 2 if (a/2)**2>b else 0)
add('near',1,(8,-8),'Return the argument closer to zero. On equal absolute values return the smaller argument.',lambda a,b:min((a,b),key=lambda n:(abs(n),n)),lambda a,b:min(a,b) if a+b>=0 else max(a,b))
add('triangle',2,(5,5),'Classify sides a,b,5. Return 0 if not a nondegenerate triangle, 3 equilateral, 2 exactly two equal, 1 otherwise.',lambda a,b:4-len({a,b,5}) if abs(a-b)<5<a+b else 0,lambda a,b:0 if 2*max(a,b,5)>=a+b+5 else 3 if a==b==5 else 2 if a==b or 5 in (a,b) else 1)
add('tariff',2,(21,3),'Charge for abs(a) units. First 10 cost 2 each, next 10 cost 3 each, further units cost 5 each. Subtract b then clamp bill to at least 0.',lambda a,b:max(0,2*abs(a)+max(0,abs(a)-10)+2*max(0,abs(a)-20)-b),lambda a,b:max(0,sum(2 if i<10 else 3 if i<20 else 5 for i in range(abs(a)))-b))
add('cyclic_game',2,(-1,0),'Reduce a,b modulo 3 to rock=0, paper=1, scissors=2. Return 1 if a wins, -1 if b wins, 0 for tie.',lambda a,b:(0,1,-1)[(a-b)%3],lambda a,b:0 if a%3==b%3 else 1 if (a%3,b%3) in ((0,2),(1,0),(2,1)) else -1)
add('overlap',2,(-4,4),'Length of intersection of real closed intervals [a,a+7] and [b,b+4], 0 when disjoint.',lambda a,b:max(0,min(a+7,b+4)-max(a,b)),lambda a,b:len(set(range(a,a+7))&set(range(b,b+4))))

group = 3
add('even',2,(-3,6))
add('range_sum',1,(-6,13))
add('fibonacci',2,(14,-10),'Fibonacci number at index abs(a-b) modulo 10007. F0=0, F1=1.',lambda a,b:fib(abs(a-b)),lambda a,b:iterative(abs(a-b)))
add('collatz',3,(27,0),'Steps until abs(a+b) reaches 1, replacing even n by n/2 and odd n by 3*n+1. Return 0 for start 0.',lambda a,b:steps(abs(a+b)),lambda a,b:recursive(abs(a+b)))
add('alternating',2,(-4,8),'Sum integers from min(a,b) to max(a,b) inclusive with alternating signs, starting with plus.',lambda a,b:sum(i*(-1)**k for k,i in enumerate(range(min(a,b),max(a,b)+1))),lambda a,b:(a+b)//2 if (a-b)%2==0 else -(abs(a-b)+1)//2)
add('square_sum',2,(-4,4),'Sum squares of all integers between a and b inclusive, in either order.',lambda a,b:sum(i*i for i in range(min(a,b),max(a,b)+1)),lambda a,b:(max(a,b)*(max(a,b)+1)*(2*max(a,b)+1)-(min(a,b)-1)*min(a,b)*(2*min(a,b)-1))//6)
add('factorial',2,(19,21),'Return factorial of abs(a+b) modulo 1009. Zero factorial is one.',lambda a,b:m.factorial(abs(a+b))%1009,lambda a,b:m.prod(range(2,abs(a+b)+1))%1009)
add('doubling',2,(0,63),'Smallest k>=0 such that (abs(a)+1)*2^k is strictly greater than abs(b).',lambda a,b:(abs(b)//(abs(a)+1)).bit_length(),lambda a,b:next(k for k in range(9) if (abs(a)+1)<<k>abs(b)))
add('euclid_steps',2,(55,34),'Count iterations of (x,y)=(y,x%y) starting at (abs(a),abs(b)) until y is zero.',lambda a,b:euclid(abs(a),abs(b)),lambda a,b:divisions(abs(a),abs(b)))
add('triangular',2,(10,5),'Largest k>=0 with 1+2+...+k <= abs(a+b).',lambda a,b:(m.isqrt(8*abs(a+b)+1)-1)//2,lambda a,b:sum(k*(k+1)<=2*abs(a+b) for k in range(1,21)))


group = 4
add('digit_sum',1,(90,10))
add('distinct',2,(11,10))
add('palindrome',2,(12,21))
add('reverse',2,(90,-9))
add('digit_product',1,(10,99),'Product of all decimal digits in abs(a) and abs(b) together. Zero contributes a zero digit.',lambda a,b:m.prod(ds(a)+ds(b)),lambda a,b:m.prod(digits(a))*m.prod(digits(b)))
add('occurrences',2,(77,-7),'Count occurrences of digit abs(b)%10 in decimal abs(a). Zero has one digit.',lambda a,b:ds(a).count(abs(b)%10),lambda a,b:sum(x==abs(b)%10 for x in digits(a)))
add('digital_root',2,(99,99),'Repeatedly sum decimal digits of abs(a*b) until one digit remains and return it.',lambda a,b:(abs(a*b)-1)%9+1 if a*b else 0,lambda a,b:sum(ds(sum(ds(sum(ds(a*b)))))))
add('carry',3,(99,1),'Count decimal columns producing a carry when adding abs(a) and abs(b), including propagated carries.',lambda a,b:(sum(ds(a))+sum(ds(b))-sum(ds(abs(a)+abs(b))))//9,lambda a,b:sum(abs(a)%k+abs(b)%k>=k for k in (10,100,1000)))
add('concat',1,(-12,0),'Interpret decimal abs(a) followed by decimal abs(b) as a base-10 integer. Zero uses one digit.',lambda a,b:int(str(abs(a))+str(abs(b))),lambda a,b:abs(a)*10**len(digits(b))+abs(b))
add('shared_digits',2,(11,12),'Count common decimal digits with multiplicity in abs(a) and abs(b), taking the smaller frequency per digit. Zero has digit 0.',lambda a,b:sum(min(ds(a).count(i),ds(b).count(i)) for i in set(ds(a))),lambda a,b:sum(min(digits(a).count(i),digits(b).count(i)) for i in range(10)))

group = 5
add('bits',2,(-1,15))
add('rotate',3,(-65,16))
add('bit_set',1,(-64,6),'Return the low byte of a with bit abs(b)%8 set to 1, bit 0 is least significant. Return 0..255.',lambda a,b:(a&255)|(1<<(abs(b)%8)),lambda a,b:sum(2**i for i in range(8) if i==abs(b)%8 or a//2**i%2))
add('bit_run',2,(-1,85),'Longest run of consecutive one bits in the low byte of a XOR b. No wraparound.',lambda a,b:max(map(len,format((a^b)&255,'08b').split('0'))),lambda a,b:max(k for k in range(9) if any(((a^b)>>i)&((1<<k)-1)==(1<<k)-1 for i in range(9-k))))
add('nibbles',1,(-1,16),'Form a byte whose high four bits are the low four bits of a, and low four bits are the low four bits of b.',lambda a,b:((a&15)<<4)|(b&15),lambda a,b:a%16*16+b%16)
add('gray',2,(64,63),'Return the binary reflected Gray code of (a+b) modulo 256, using a nonnegative byte as input.',lambda a,b:((a+b)&255)^(((a+b)&255)>>1),lambda a,b:sum(1<<i for i in range(8) if ((a+b)%256>>i)&3 in (1,2)))
add('trailing',2,(-32,32),'Count trailing zero bits in the low byte of a OR b. Return 8 for a zero byte.',lambda a,b:next((i for i in range(8) if (a|b)&(1<<i)),8),lambda a,b:sum(a%2**k==b%2**k==0 for k in range(1,9)))
add('bit_reverse',2,(1,0),'Reverse the order of the eight bits of the low byte of a+b. Return 0..255.',lambda a,b:int(format((a+b)%256,'08b')[::-1],2),lambda a,b:sum(((a+b)>>i&1)<<(7-i) for i in range(8)))
add('interleave',3,(15,0),'Interleave low four bits of each input. Bit i of a goes to 2*i, bit i of b to 2*i+1, for i=0..3.',lambda a,b:sum(((a>>i&1)+2*(b>>i&1))*4**i for i in range(4)),lambda a,b:int(''.join(x+y for x,y in zip(format(b%16,'04b'),format(a%16,'04b'))),2))
add('bit_subset',2,(-1,3),'Return 1 if every set bit of the low byte of a is also set in the low byte of b, else 0.',lambda a,b:int((a&~b&255)==0),lambda a,b:int(all(a//2**i%2<=b//2**i%2 for i in range(8))))


@lru_cache(None)
def pascal(n,k):
    if k<0 or k>n:
        return 0
    return 1 if k in (0,n) else (pascal(n-1,k-1)+pascal(n-1,k))%1009


@lru_cache(None)
def partition(n,k):
    if n==0:
        return 1
    if k==0 or n<0:
        return 0
    return (partition(n,k-1)+partition(n-k,k))%1009


@lru_cache(None)
def coins(n,k):
    table = [1]+[0]*n
    for i in range(1,k+1):
        for j in range(i,n+1):
            table[j] += table[j-i]
    return table[n]%1009


@lru_cache(None)
def catalan(n):
    return sum(catalan(i)*catalan(n-i-1) for i in range(n))%1009 if n else 1


group = 6
add('change',3,(6,0))
add('choose',3,(50,25),'Number of subsets of size abs(b) from abs(a) distinct objects, modulo 1009.',lambda a,b:m.comb(abs(a),abs(b))%1009,lambda a,b:pascal(abs(a),abs(b)))
add('permutations',2,(9,10),'Number of ordered selections of abs(b) distinct elements without replacement from abs(a) distinct elements, modulo 1009.',lambda a,b:m.perm(abs(a),abs(b))%1009,lambda a,b:m.prod(abs(a)-i for i in range(abs(b)))%1009)
add('paths',3,(60,40),'Count shortest paths from (0,0) to (abs(a),abs(b)) using right and up unit moves, modulo 1009.',lambda a,b:m.comb(abs(a)+abs(b),abs(a))%1009,lambda a,b:pascal(abs(a)+abs(b),abs(b)))
add('handshake',1,(3,4),'Number of unordered pairs of different people from a single group of abs(a)+abs(b) people.',lambda a,b:m.comb(abs(a)+abs(b),2),lambda a,b:sum(range(abs(a)+abs(b))))
add('dice',2,(6,7),'Two distinguishable dice have faces 1..abs(a). Count ordered outcomes summing to b. Zero faces give zero outcomes.',lambda a,b:max(0,min(abs(a),b-1)-max(1,b-abs(a))+1),lambda a,b:sum(1<=b-i<=abs(a) for i in range(1,abs(a)+1)))
add('partitions',3,(12,3),'Number of unordered partitions of abs(a) into positive parts at most abs(b), modulo 1009. Empty partition allowed.',lambda a,b:partition(abs(a),abs(b)),lambda a,b:coins(abs(a),abs(b)))
add('brackets',3,(8,4),'Count balanced strings of n pairs of parentheses modulo 1009 where n=abs(a-b). Include the empty string.',lambda a,b:m.comb(2*abs(a-b),abs(a-b))//(1+abs(a-b))%1009,lambda a,b:catalan(abs(a-b)))
add('binary_words',3,(6,4),'Number of binary strings of length abs(a) with exactly abs(b) ones and no adjacent ones, modulo 1009.',lambda a,b:m.comb(max(0,abs(a)-abs(b)+1),abs(b))%1009,lambda a,b:pascal(abs(a)+1-abs(b),abs(b)))
add('rectangles',2,(2,3),'Number of axis-aligned rectangles with positive area and grid vertices in a grid of abs(a) by abs(b) unit cells.',lambda a,b:m.comb(abs(a)+1,2)*m.comb(abs(b)+1,2),lambda a,b:sum(range(abs(a)+1))*sum(range(abs(b)+1)))

group = 7
add('circle',2,(-48,54))
add('grid',2,(-8,8))
add('quadrant',1,(-5,-6),'Quadrant of point (a,b), numbered counterclockwise from 1 at (+,+). Return 0 on axes.',lambda a,b:0 if a*b==0 else 1 if a>0 and b>0 else 2 if b>0 else 3 if a<0 else 4,lambda a,b:{(1,1):1,(-1,1):2,(-1,-1):3,(1,-1):4}.get((m.copysign(1,a),m.copysign(1,b)),0) if a*b else 0)
add('radius',2,(3,4),'Floor of Euclidean distance from origin to (a,b).',lambda a,b:m.isqrt(a*a+b*b),lambda a,b:int(m.hypot(a,b)))
add('lattice',3,(6,9),'Number of integer-coordinate points strictly inside the line segment from origin to (a,b), excluding endpoints. Return 0 for zero length.',lambda a,b:max(0,m.gcd(a,b)-1),lambda a,b:sum((b*i)%a==0 for i in range(1,abs(a))) if a else max(0,abs(b)-1))
add('diamond',1,(6,4),'Return 1 for points (a,b) inside or on the diamond with vertices (+/-10,0),(0,+/-10), else 0.',lambda a,b:int(abs(a)+abs(b)<=10),lambda a,b:int(max(abs(a+b),abs(a-b))<=10))
add('knight',2,(1,1),'Number of legal knight moves from square (a,b) on an empty 8 by 8 board indexed 1..8. Outside board return 0.',lambda a,b:sum(1<=a+x<=8 and 1<=b+y<=8 for x in (-2,-1,1,2) for y in (-2,-1,1,2) if abs(x)+abs(y)==3) if 1<=a<=8 and 1<=b<=8 else 0,lambda a,b:sum((a-i)**2+(b-j)**2==5 for i in range(1,9) for j in range(1,9)) if 1<=a<=8 and 1<=b<=8 else 0)
add('area',2,(2,3),'Twice the unsigned triangle area for vertices (1,2),(4,6),(a,b).',lambda a,b:abs(3*(b-2)-4*(a-1)),lambda a,b:abs(6+4*b+2*a-8-6*a-b))
add('box',2,(6,8),'Squared Euclidean distance from (a,b) to nearest point of closed rectangle [-3,3] x [-5,5].',lambda a,b:max(abs(a)-3,0)**2+max(abs(b)-5,0)**2,lambda a,b:min((a-i)**2 for i in range(-3,4))+min((b-j)**2 for j in range(-5,6)))
add('spiral_ring',3,(2,-2),'Walk the square boundary of radius r=max(abs(a),abs(b)), starting at (r,r), moving left first then counterclockwise in unit steps. Steps to first reach (a,b), zero at origin.',lambda a,b:ring(a,b),lambda a,b:ring_order()[a,b])


def ring(a,b):
    r = max(abs(a),abs(b))
    if b==r: return r-a
    if a==-r: return 3*r-b
    if b==-r: return 5*r+a
    return 7*r+b


@lru_cache(None)
def ring_order():
    result = {(0,0):0}
    for r in range(1,101):
        a = b = r
        for i in range(8*r):
            result[a,b] = i
            x,y = [(-1,0),(0,-1),(1,0),(0,1)][i//(2*r)]
            a,b = a+x,b+y
    return result


def year(a):
    return 2000+a


def month(a,b):
    if not 1<=b<=12:
        return 0
    return (31,28+int(a%4==0 and a!=-100 and a!=100),31,30,31,30,31,31,30,31,30,31)[b-1]


def jan(a):
    return dt.date(year(a),1,1)


group = 8
add('clock',2,(-24,-1))
add('weekend',3,(-2,7))
add('month',2,(-100,2),'Days in month b (January=1) of Gregorian year 2000+a, or 0 for invalid month.',month,lambda a,b:calendar.monthrange(year(a),b)[1] if 1<=b<=12 else 0)
add('leaps',3,(-100,100),'Count leap years in the inclusive interval between Gregorian years 2000+a and 2000+b, either order.',lambda a,b:calendar.leapdays(year(min(a,b)),year(max(a,b))+1),lambda a,b:sum(month(i,2)==29 for i in range(min(a,b),max(a,b)+1)))
add('weekday',3,(0,-1),'Gregorian weekday b days after January 1 of year 2000+a. Negative offsets go backwards. Monday=0 through Sunday=6.',lambda a,b:(jan(a)+dt.timedelta(days=b)).weekday(),lambda a,b:(a+5+b+(year(a)-1)//4-1999//4-(year(a)-1)//100+1999//100+(year(a)-1)//400-1999//400)%7)
add('midnights',2,(23,60),'Starting at hour a modulo 24 (nonnegative), minute zero, add b minutes. Return signed day offset from the starting date.',lambda a,b:(a%24*60+b)//1440,lambda a,b:(dt.datetime(2000,1,1,a%24)+dt.timedelta(minutes=b)).day-1 if a%24*60+b>=0 else -1)
add('elapsed',1,(23,0),'Forward whole hours from hour a to hour b on a 24-hour clock, both wrap. Return 0 for equal positions.',lambda a,b:(b-a)%24,lambda a,b:next(i for i in range(24) if (a+i)%24==b%24))
add('quarters',2,(15,30),'Count multiples of 15 in the time interval (a,b] in minutes. Return 0 if b<=a.',lambda a,b:max(0,b//15-a//15),lambda a,b:sum(i%15==0 for i in range(a+1,b+1)))
add('angle',2,(3,15),'At hour a modulo 12 and minute b modulo 60 (both nonnegative), return twice the smaller angle in degrees between continuously moving hour and minute hands.',lambda a,b:180*2-abs(abs(60*(a%12)-11*(b%60))-360),lambda a,b:min((s*(a*60-11*(b%60)))%720 for s in (-1,1)))
add('ordinal',2,(0,3),'Day of year (January 1 is 1) of the first day of month b in Gregorian year 2000+a. Return 0 for invalid month.',lambda a,b:sum(month(a,i) for i in range(1,b))+1 if 1<=b<=12 else 0,lambda a,b:(dt.date(year(a),b,1)-jan(a)).days+1 if 1<=b<=12 else 0)


def happy(n):
    seen = set()
    while n>1 and n not in seen:
        seen.add(n)
        n = sum(d*d for d in ds(n))
    return int(n==1)


@lru_cache(None)
def happy2(n):
    for _ in range(30):
        n = sum(d*d for d in digits(n))
    return int(n==1)


def zeroes(n):
    return sum(n//k for k in (5,25,125))


@lru_cache(None)
def palindrome_count(n):
    return sum(str(i)==str(i)[::-1] for i in range(n+1))


group = 9
add('power',3,(-4,7))
add('happy',3,(19,0),'Return 1 if abs(a+b) eventually reaches 1 by repeatedly replacing it with the sum of squares of its decimal digits, else 0.',lambda a,b:happy(abs(a+b)),lambda a,b:happy2(abs(a+b)))
add('pal_count',2,(9,22),'Count nonnegative decimal palindromes in the inclusive interval between a and b, either order. Include zero.',lambda a,b:palindrome_count(max(a,b))-palindrome_count(min(a,b)-1),lambda a,b:sum(i<10 or i%11==0 and i<100 for i in range(max(0,min(a,b)),max(a,b)+1)))
add('prime_digits',3,(23,37),'Sum the primes in the inclusive interval between a and b whose decimal digit sum is also prime. Either order.',lambda a,b:sum(n for n in PRIMES if min(a,b)<=n<=max(a,b) and sum(ds(n)) in PRIMES),lambda a,b:sum(i for i in range(min(a,b),max(a,b)+1) if prime(i) and prime(sum(digits(i)))))
add('zeros',3,(25,5),'Number of trailing decimal zeros of the binomial coefficient C(abs(a),abs(b)). Return -1 if abs(b)>abs(a).',lambda a,b:binzeros(abs(a),abs(b)),lambda a,b:len(str(m.comb(abs(a),abs(b))))-len(str(m.comb(abs(a),abs(b))).rstrip('0')) if abs(a)>=abs(b) else -1)
add('smooth',3,(25,32),'Count positive integers between a and b inclusive, either order, whose only possible prime factors are 2,3,5. Include 1.',lambda a,b:sum(min(a,b)<=i<=max(a,b) for i in SMOOTH),lambda a,b:sum(all(i%p for p in PRIMES if 5<p<=i) for i in range(max(1,min(a,b)),max(a,b)+1)))
add('max_bits',2,(-3,3),'Smallest integer in the inclusive interval between a and b with the most set bits in its low byte. Either order.',lambda a,b:max(range(min(a,b),max(a,b)+1),key=lambda i:(i&255).bit_count()),lambda a,b:min((-bin(i%256).count("1"),i) for i in range(min(a,b),max(a,b)+1))[1])
add('sqfree',3,(-9,9),'Count positive square-free numbers in the inclusive interval between a and b, either order. Include 1.',lambda a,b:sum(all(i%(j*j) for j in range(2,m.isqrt(i)+1)) for i in range(max(1,min(a,b)),max(a,b)+1)),lambda a,b:len(set(range(max(1,min(a,b)),max(a,b)+1))-SQUARE_MULTIPLES))
add('coprime_sum',2,(12,8),'Sum integers in 1..abs(a) that are coprime to b, using gcd(i,0)=i.',lambda a,b:sum(i for i in range(1,abs(a)+1) if m.gcd(i,b)==1),lambda a,b:sum(i for i in range(1,abs(a)+1) if all(i%p for p in FACTORS[abs(b)])))
add('binary_pal',3,(9,15),'Count positive numbers in the inclusive interval between a and b whose binary expansion without leading zeros is a palindrome. Either order.',lambda a,b:sum(bin(i)[2:]==bin(i)[2:][::-1] for i in range(max(1,min(a,b)),max(a,b)+1)),lambda a,b:sum(min(a,b)<=i<=max(a,b) for i in BINARY_PALS))


def binzeros(n,k):
    if k>n:
        return -1
    def twos(x):
        return x-x.bit_count()
    return min(fn(n)-fn(k)-fn(n-k) for fn in (zeroes,twos))


SMOOTH = {2**i*3**j*5**k for i in range(7) for j in range(5) for k in range(3) if 2**i*3**j*5**k<=100}
SQUARE_MULTIPLES = {p*p*k for p in (2,3,5,7) for k in range(1,26)}
FACTORS = {n:[p for p in PRIMES if p<=100 and n%p==0] for n in range(101)}
BINARY_PALS = {i for i in range(1,101) if all((i>>k&1)==(i>>(i.bit_length()-1-k)&1) for k in range(i.bit_length()//2))}

