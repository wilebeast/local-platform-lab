"""三份示例协议各自的现金分配，单位为分。只验算给定样例。"""
gross, processing, refund = 10000, 200, 4000
remaining = gross - refund
for role, initial, final in [
    ('甲', gross - processing, remaining - processing),
    ('乙', gross - 500, remaining - 500),
    ('丙', gross * 90 // 100, remaining * 90 // 100),
]:
    platform = gross - processing - initial
    after = remaining - processing - final
    assert (initial - final) + (platform - after) == refund
    assert final + after + processing + refund == gross
    assert (final, after) == {'甲': (5800, 0), '乙': (5500, 300), '丙': (5400, 400)}[role]
    print(role, '工作室、平台结余（分）', initial, platform, '→', final, after)
advance = refund - 1200
assert advance == 2800 and advance - 1800 == 1000
assert advance <= 3000 < 2 * advance
print('乙垫付 28 元，抵扣 18 元，还有 10 元待收')
