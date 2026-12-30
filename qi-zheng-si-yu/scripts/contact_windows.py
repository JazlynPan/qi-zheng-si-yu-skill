"""原流位置核對。只在同一情境連結連續採樣，沒有相位容許度。"""
from copy import deepcopy
from datetime import timedelta
from math import isfinite

if __package__:
    from . import palace_structure as ps, local_ephemeris as sky
else:
    import palace_structure as ps
    import local_ephemeris as sky

instant, iso = ps.boundaries.instant, ps.boundaries.iso


def angle(value):
    return type(value) in (float,int) and isfinite(value) and 0 <= value < 360


def targets(chart, ctx):
    """只接受明示本命 ECT，不能從宿名、古度或盤心度數推回黃經。"""
    raw=chart.get('timeline',{}).get('natal_ect',{})
    if not isinstance(raw,dict):
        raise ValueError('natal_ect 須為星名及 ECT 黃經的物件')
    cfg=ctx['config']
    opts=cfg.get('local_ephemeris') or {}
    supported=(cfg.get('coord_system'),cfg.get('degree_model'),cfg.get('xiu_system'))==(
        'ECT','uniform_30','回歸今宿')
    valid, pending={},{}
    for name,value in raw.items():
        if name not in ps.STARS or not angle(value):
            raise ValueError('本命 ECT 星名或黃經無效')
        if not (supported and opts.get('zero_branch') in tuple(ps.t.BR)
                and type(opts.get('branch_step')) is int and opts['branch_step'] in (-1,1)):
            pending[name]='無共用 ECT 平分制與起宮設定'
        elif chart.get('boundary_warning'):
            pending[name]='原盤標示交界待核'
        elif name in ('羅睺','計都') and (cfg.get('node_convention') not in (
                'rahu_ascending','rahu_descending','chinese_desc_rahu','indian_asc_rahu')
                or opts.get('node_mode') not in ('mean','true')):
            pending[name]='交點取法或羅計方向未定'
        elif name=='月孛' and opts.get('apogee_mode') not in ('mean','true','osculating'):
            pending[name]='月孛口徑未定'
        elif name=='紫氣' and (not opts.get('ji_source') or opts.get('ji_source')==ps.t.U):
            pending[name]='箕初來源未定'
        elif name not in ctx['positions']:
            pending[name]='缺本命落支'
        elif sky.project(value,opts)[0]!=ctx['positions'][name]:
            raise ValueError(name+'本命 ECT 與落支矛盾')
        else:
            valid[name]=value
    return valid,pending


def solve(star, target, start, end):
    """僅解星曆有連續黃經的慢行五星。時間包圍縮至一秒，非天文測量精度。"""
    engine=sky.engine()
    def diff(x):
        t=engine.Time.Make(x.year,x.month,x.day,x.hour,x.minute,x.second+x.microsecond/1e6)
        return sky.delta(sky.longitude(engine,t,star),target)
    lo,hi=diff(start),diff(end)
    if lo*hi>=0 or abs(lo-hi)>=180:
        return None
    while end-start>timedelta(seconds=1):
        mid=start+(end-start)/2
        d=diff(mid)
        if d==0:
            return [iso(mid),iso(mid)]
        if (d<0)==(lo<0):
            start=mid
        else:
            end=mid
    return [iso(start),iso(end)]


def track(rows, star, gap):
    """缺樣、火星資格中斷或步距超界皆斷鏈，不能用空白證明離宮。"""
    previous=None
    current=None
    visited=set()
    runs=[]
    for row in rows:
        stamp=instant(row['id'])
        branch=row['positions'].get(star)
        if not ps.usable_sample(row,star):
            visited.clear()
            previous=current=None
            continue
        if previous and (not gap or stamp-previous[0]>gap):
            visited.clear()
            previous=current=None
        if not current or current['支']!=branch:
            edge=[iso(previous[0]),iso(stamp)] if previous else None
            if current:
                current['離開窗']=edge
                current['鄰後']=row
            current=dict(星=star,支=branch,進入窗=edge,離開窗=None,
                         離宮後重訪=branch in visited,鄰前=previous[1] if previous else None,
                         鄰後=None,點=[])
            visited.add(branch)
            runs.append(current)
        current['點'].append(row)
        previous=(stamp,row)
    return runs


def describe(run, targets, root):
    star=run['星']
    rows=run.pop('點')
    prior,later=run.pop('鄰前'),run.pop('鄰後')
    chain=[r for r in [prior,*rows,later] if r]
    run.update(採樣首尾=[rows[0]['id'],rows[-1]['id']],次數=len(rows),
               行度變化=[],精確同經=[],跨越候選窗=[],黃經缺樣=any(
                   not angle(r.get('sky',{}).get(star,{}).get('ECT')) for r in rows))
    for row in rows:
        state=row.get('sky',{}).get(star,{}).get('motion')
        if not run['行度變化'] or run['行度變化'][-1]['行度']!=state:
            run['行度變化'].append(dict(起=row['id'],行度=state))
    for name,x in targets.items():
        last=None
        for row in chain:
            value=row.get('sky',{}).get(star,{}).get('ECT')
            if not angle(value):
                run['黃經缺樣']=True
                last=None
                continue
            if value==x and row['positions'][star]==run['支']:
                run['精確同經'].append(dict(原星=name,時窗=[row['id']]*2,依據='採樣值相等'))
            if last:
                lo,prev=last
                hi=row['id']
                a,b=sky.delta(prev,x),sky.delta(value,x)
                if a*b<0 and abs(a-b)<180:
                    # 正負 180° 跳變不是同經，四餘缺連續算式只保留候選窗。
                    solved=(root(star,x,instant(lo),instant(hi))
                            if star in ('木星','土星','火星') else None)
                    if solved:
                        run['精確同經'].append(dict(原星=name,時窗=solved,依據='本地 ECT 同經包圍'))
                    else:
                        run['跨越候選窗'].append(dict(原星=name,時窗=[lo,hi]))
            last=(row['id'],value)
    return run


def visits(ctx, segment, coords, gap, root=solve):
    out=dict(起=segment['start_utc'],迄=segment['end_utc'],情境=segment['scenario_id'],
             狀態='待核',過宮=[],衝突=segment.get('conflict',[]),缺項=segment.get('missing',[]))
    if segment.get('precision')!='instant' or out['衝突']:
        return out
    rows,check,rejected=ps.checked_samples(segment)
    accepted=[s for s in ps.TRANSIT_STARS if any(s in r['positions'] for r in rows)]
    out.update(狀態=check,剔除星=rejected,採樣星=accepted,分星採樣=ps.sample_detail(rows,rejected),
               未採樣星=[s for s in ps.TRANSIT_STARS if s not in accepted and s not in rejected])
    if not rows:
        return out
    branch=segment.get('major_limit')
    tai=segment.get('tai_sui_branch')
    moves=ps.t.year_moves(tai) if tai in tuple(ps.t.BR) else {}
    lords={'命宮主':ps.palace_lord(ctx['life']),'身宮主':ps.palace_lord(ctx['body']),
           '大限宮主':ps.palace_lord(branch) if branch in tuple(ps.t.BR) else None}
    out['諸主']=lords
    for star in ps.TRANSIT_STARS:
        for run in track(rows,star,gap):
            point=run['支']
            residents=[s for s in ps.STARS if ctx['positions'].get(s)==point]
            run.update(本主=[k for k,v in lords.items() if v==star],
                       原守=residents,原流同星=present_at(ctx,star,point),
                       有原守=True if residents else (False if len(ctx['positions'])==11 else None),
                       大限同支=(point==branch if lords['大限宮主'] else None),
                       太歲四動=moves.get(point,'未見四動') if moves else None)
            angles={s:coords[s] for s in residents if s in coords}
            run['缺本命黃經']=[s for s in residents if s not in coords]
            out['過宮'].append(describe(run,angles,root))
    return out


def present_at(ctx,star,point):
    return ctx['positions'][star]==point if star in ctx['positions'] else None


def exact_index(segments):
    """只合併同一項天文觀測。不同太歲、限宮及四動仍按來源段查。插值候選不入列。"""
    events={}
    raw=0
    for number,segment in enumerate(segments,1):
        for run in segment['過宮']:
            for hit in run['精確同經']:
                lo,hi=map(instant,hit['時窗'])
                if not instant(segment['起'])<=lo<=hi<instant(segment['迄']):
                    raise ValueError('同經時窗超出來源段')
                key=lo,hi,run['星'],hit['原星'],run['支']
                entry=events.setdefault(key,dict(流曜=run['星'],原星=hit['原星'],支=run['支'],
                                                  時窗UTC=[iso(lo),iso(hi)],來源=[]))
                entry['來源'].append(dict(分段序號=number,情境=segment['情境'],依據=hit['依據']))
                raw+=1
    return dict(原列數=raw,獨立時窗數=len(events),時窗=[events[k] for k in sorted(events)],
                口徑='同一流曜、本命星、宮支與 UTC 時窗只列一次。次數不代表吉凶、事件數或證據強度。')


def build(chart,facts,years):
    ctx=ps.rc.context(chart,facts)
    coords,pending=targets(chart,ctx)
    days=(ctx['config'].get('local_ephemeris') or {}).get('step_days')
    gap=timedelta(days=days) if type(days) is int and 1<=days<=30 else None
    segments=[visits(ctx,s,coords,gap) for year in years for s in year.get('segments',[])]
    refs={k:ps.sources()[k] for k in ('宮主','四動','流年')}
    refs.update(ps.read_sources('contact_sources'))
    return dict(版本=1,分段=segments,同經彙整=exact_index(segments),可核本命黃經=coords,口徑待核=pending,出處=deepcopy(refs),
                限制=['同宮不等於同度。進出只列相鄰採樣所夾的時窗，缺口與段界留空。',
                      '同經只比明示本命 ECT。數值包圍不保證找到相鄰點之間的所有折返。',
                      '原流同支是位置事實，未見太歲不刪資料。流曜不跨層生剋本命，不推事件。'])
