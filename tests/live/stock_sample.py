"""供人工验收的示例需求：按品类汇总数量，记录零库存品类。"""


def total_quantity(items):
    return sum(quantity for _, quantity in items)
