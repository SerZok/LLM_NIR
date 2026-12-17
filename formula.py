"""Small integer expression interpreter. No execution of model code."""
import ast
import math
import operator

BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
          ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.BitAnd: operator.and_,
          ast.BitOr: operator.or_, ast.BitXor: operator.xor}
COMPARE = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
           ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}
FUNCTIONS = dict(min=min, max=max, abs=abs, gcd=math.gcd, lcm=math.lcm,
                 isqrt=math.isqrt, bit_count=int.bit_count, int=int)


def calculate(expression, pairs):
    if not isinstance(expression,str) or len(expression)>400:
        raise ValueError('Expected a short expression')
    tree = ast.parse(expression.strip(),mode='eval').body
    if sum(1 for _ in ast.walk(tree))>100:
        raise ValueError('Expression too complex')

    def visit(node):
        value = compute(node)
        if abs(value)>2**63-1:
            raise ValueError('Intermediate value too large')
        return int(value)

    def compute(node):
        if isinstance(node,ast.Constant) and type(node.value) is int:
            return node.value
        if isinstance(node,ast.Name):
            return variables[node.id]
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.USub):
            return -visit(node.operand)
        if isinstance(node,ast.BinOp):
            x,y = visit(node.left),visit(node.right)
            if isinstance(node.op,ast.Pow) and y==2:
                return x*x
            return BINARY[type(node.op)](x,y)
        if isinstance(node,ast.Compare) and len(node.ops)==1:
            return COMPARE[type(node.ops[0])](visit(node.left),visit(node.comparators[0]))
        if isinstance(node,ast.IfExp):
            return visit(node.body if visit(node.test) else node.orelse)
        if isinstance(node,ast.BoolOp):
            for term in node.values:
                value = visit(term)
                if bool(value) == isinstance(node.op,ast.Or):
                    break
            return value
        if isinstance(node,ast.Call) and not node.keywords:
            if isinstance(node.func,ast.Name):
                return FUNCTIONS[node.func.id](*(visit(arg) for arg in node.args))
            if isinstance(node.func,ast.Attribute):
                obj = node.func.value
                if isinstance(obj,ast.Name) and obj.id=='math':
                    return FUNCTIONS[node.func.attr](*(visit(arg) for arg in node.args))
                if node.func.attr=='bit_count' and not node.args:
                    return visit(obj).bit_count()
        raise ValueError('Unsupported operator')

    rows = []
    for a,b in pairs:
        variables = dict(a=a,b=b)
        result = visit(tree)
        if not -2**31 <= result < 2**31:
            raise ValueError('Expected a C++ int')
        rows.append([a,b,result])
    return rows
