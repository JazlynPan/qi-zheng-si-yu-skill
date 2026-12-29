"""由真值保管人執行。沿用 R81 鎖檔及五年窗驗證，僅輸出整組統計。"""
import json
import sys

if __package__:
    from . import r81_pairs
else:
    import r81_pairs


def summarize(windows, baseline, local, actual):
    pair = r81_pairs.score(windows, baseline, local, actual)
    count = len(pair)
    if count != 5:
        raise ValueError('R81 僅接受完整五案')
    errors = [v['絕對年差'] for v in pair.values()]

    def stats(values):
        return dict(精確命中=values.count(0), 一年內=sum(x <= 1 for x in values),
                    MAE=sum(values) / len(values))

    middle = [abs(start + 2 - actual[k]) for k, start in windows.items()]
    # 固定已鎖定的真實分布。各窗五種選擇等機率，逐項枚舉而不抽樣。
    random_errors = [abs(start + i - actual[k])
                     for k, start in windows.items() for i in range(5)]
    expected = stats(random_errors)
    for key in ('精確命中', '一年內'):
        expected[key] /= 5
    return dict(樣本數=count, 基準組=stats([e[0] for e in errors]),
                星曆組=stats([e[1] for e in errors]), 固定第三年=stats(middle),
                均勻隨機期望命中數與年差=expected)


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) != 8:
        sys.exit('沿用 R81 四份檔案及其鎖定 SHA-256，順序為年份窗、基準、星曆、真值')
    try:
        data = [r81_pairs.load(*args[i:i+2]) for i in range(0, 8, 2)]
        print(json.dumps(summarize(*data), ensure_ascii=False))
    except (OSError, ValueError, TypeError, AttributeError):
        sys.exit('請核對四份鎖檔、配對與五年窗')
