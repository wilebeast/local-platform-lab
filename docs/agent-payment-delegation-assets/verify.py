"""教学算例。金额为分，枚举串行化后的两种顺序，不模拟实际支付。"""
from itertools import permutations

def check():
    limit = 1_000_000
    for first, second in permutations([620_000, 410_000]):
        held = 0
        result = []
        for n in (first, second):
            ok = 0 < n <= limit - held
            if ok:
                held += n
            result.append(ok)
        assert result == [True, False] and held == first
        print('先占', first // 100, '可用', (limit-held)//100, '后一笔差', (second+held-limit)//100)
    spent, held = 620_000, 360_000
    free = limit - spent - held
    assert free == 20_000
    assert 410_000 - held - free == 30_000
    assert 370_000 - held <= free
    assert spent + 370_000 == 990_000
    assert spent + held + 370_000 == 1_350_000
    assert spent + 410_000 > limit
    print('补占失败差 300，换店总价 9,900，误释放后重复购买可达 13,500')

if __name__ == '__main__':
    check()
