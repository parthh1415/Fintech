"""Reproduce Sunny's declared one-factor-at-a-time experiments, offline.

From backend: .venv/bin/python scripts/evaluate.py --output ../docs/evidence
Each attempted variant is recorded, including failures. This is not a search
for parameters that beat buy-and-hold. Production defaults remain unchanged.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
from hedgewise import data, estimation, validation
from hedgewise.engine import Assumptions, normalize, audit, thresholds, run
from hedgewise.standin.objective import compare

BASE = dict(lookback_years=3, rebalance_months=12, max_weight=.6,
            min_audit_windows=6, covariance_frequency='daily')
DEMO = {'SPY':40, 'XLK':20, 'VEA':10, 'AGG':25, 'GLD':5}


def variants():
    yield 'baseline', {}, 3, DEMO
    for key, values in [('rebalance_months', [6,24]), ('lookback_years', [1,5]),
                        ('min_audit_windows', [4,5]), ('covariance_frequency', ['weekly','monthly'])]:
        for value in values:
            yield f'{key}_{value}', {key:value}, 3, DEMO
    for gamma in [2,5]:
        yield f'risk_aversion_{gamma}', {}, gamma, DEMO
    yield 'start_60_40', {}, 3, {'SPY':60,'AGG':40}


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False)+'\n')


def code_fingerprint():
    paths = sorted((ROOT/'backend/hedgewise').rglob('*.py'))
    paths += [Path(__file__).resolve(), ROOT/'backend/requirements.lock']
    files = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    digest = hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()
    return {'sha256':digest, 'files':files}


def reconstruct(result, observations):
    """Independent dollar-position replay, used for attribution and endpoint checks."""
    returns = data.daily_returns().loc[result['period']['start']:]
    targets = {d['date']:d['after'] for d in observations}
    paths, pnls = {}, {}
    for name in result['strategies']:
        holdings = None
        cumulative = pd.Series(0.,index=returns.columns)
        rows, attrs = [], []
        for day,r in returns.iterrows():
            key = str(day.date())
            if key in targets:
                desired = pd.Series(targets[key][name]).reindex(returns.columns)
                if holdings is None:
                    old = pd.Series(observations[0]['before'][name]).reindex(returns.columns)
                    wealth = 1.
                else:
                    wealth = holdings.sum()
                    old = holdings / wealth
                fee = wealth * .001 * float((desired-old).abs().sum())
                holdings = (wealth-fee) * desired
                cumulative['trading_cost'] = cumulative.get('trading_cost',0.) - fee
            gains = holdings * r
            cumulative.loc[returns.columns] += gains
            holdings += gains
            rows.append(float(holdings.sum()))
            attrs.append(cumulative.copy())
        start = returns.index[0]-pd.Timedelta(days=1)
        paths[name] = pd.Series([1.]+rows,index=[start]+list(returns.index))
        pnls[name] = pd.DataFrame([pd.Series(0.,index=cumulative.index)]+attrs,
                                  index=paths[name].index).fillna(0.)
        np.testing.assert_allclose(paths[name].iloc[-1],result['strategies'][name]['final_value'],rtol=1e-12)
    return paths,pnls


def investigate(result, observations):
    d=next(x for x in observations if x['date']=='2020-07-27')
    old=pd.Series(d['before']['audited']).reindex(data.tickers())
    rec=pd.Series(d['recommended']).reindex(data.tickers())
    a=Assumptions()
    focus=str((rec-old).idxmax())
    scenarios=[]
    grid=[]
    for alpha in validation.VALIDATION_ALPHAS:
        values=[]
        for window in estimation.windows(pd.Timestamp(d['as_of'])):
            e=estimation.estimate(window,'historical')
            for shift in validation.SHIFTS:
                for cost in [a.cost_bps,max(2*a.cost_bps,a.cost_bps+10)]:
                    net=compare(old,old+alpha*(rec-old),e.mu,e.sigma,
                                a.with_(return_shift=shift,cost_bps=cost),focus)['net_benefit']
                    values.append(net)
                    if alpha == 1.:
                        scenarios.append({'window':window.id,'shift_pp':shift,'cost_bps':cost,'net_benefit':net})
        grid.append({'alpha':alpha,'p25_net_benefit':float(np.percentile(values,25)),
                     'min_net_benefit':min(values),'helps_share':float(np.mean(np.array(values)>.001))})
    paths,pnls=reconstruct(result,observations)
    dd={}
    for name,series in paths.items():
        trough=(series/series.cummax()-1).idxmin()
        peak=series.loc[:trough].idxmax()
        attribution=(pnls[name].loc[trough]-pnls[name].loc[peak])/series.loc[peak]
        value=float(series.loc[trough]/series.loc[peak]-1)
        np.testing.assert_allclose(attribution.sum(),value,atol=1e-12)
        dd[name]={'peak':str(peak.date()),'trough':str(trough.date()),'drawdown':value,
                  'contribution_by_asset':attribution.to_dict()}
    holding_period=data.daily_returns().loc['2020-07-27':'2022-12-30']
    return {'decision':d,'focus':focus,'neutral_band':.001,'alpha_grid':grid,
            'full_move_scenarios':scenarios,'drawdowns':dd,
            'asset_returns_2020_07_27_to_2022_12_30':((1+holding_period).prod()-1).to_dict(),
            'interpretation':'The rule maximizes the 25th percentile over 36 historical scenarios; it does not require unanimous approval by all scenarios.'}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=ROOT/'docs/evidence')
    args=parser.parse_args(); out=args.output;out.mkdir(parents=True,exist_ok=True)
    source=code_fingerprint()
    manifest={'design':'one-factor-at-a-time; 12 variants; not factorial; retain native start dates',
              'baseline':BASE,'assumptions':Assumptions().as_dict(),'starting_portfolio':DEMO,
              'generated_at':datetime.now(timezone.utc).isoformat(), 'data':data.fingerprint(),
              'source':source,'base_git_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
              'python':platform.python_version(), 'dependencies':{x:importlib.metadata.version(x) for x in ['numpy','pandas','scipy','pytest']},
              'attempts':[]}
    summaries=[]
    for name,changes,gamma,start in variants():
        settings={**BASE,**changes};a=Assumptions(risk_aversion=gamma);observations=[]
        def observe(day,as_of,before,rec,alpha,after):
            observations.append({'date':str(day.date()),'as_of':str(as_of.date()),
                'before':{k:v.to_dict() for k,v in before.items()},'recommended':rec.to_dict(),
                'alpha':alpha,'after':{k:v.to_dict() for k,v in after.items()}})
        attempt={'name':name,'settings':settings,'assumptions':a.as_dict(),'start_weights':start}
        manifest['attempts'].append(attempt)
        try:
            result=validation.walk_forward(normalize(start,'current'),a,**settings,decision_observer=observe)
            attempt.update(status='success',file=f'{name}.json',period=result['period'])
            dump(out/f'{name}.json',{'settings':attempt,'result':result,'observations':observations,
                                     'source_sha256':source['sha256'],'prices_sha256':manifest['data']['prices_sha256']})
            for strategy,metrics in result['strategies'].items():
                summaries.append({'variant':name,'strategy':strategy,**result['period'],
                                  'audit_active_from':result['audit_active_from'],
                                  **{k:v for k,v in metrics.items() if k!='curve'}})
            if name=='baseline':
                dump(out/'july_2020.json',investigate(result,observations))
            print(name,'success',flush=True)
        except Exception as exc:
            attempt.update(status='failed',error_type=type(exc).__name__,error=str(exc))
            print(name,'FAILED',str(exc),flush=True)
        dump(out/'manifest.json',manifest)
    if summaries:
        with (out/'summary.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(summaries[0]));writer.writeheader();writer.writerows(summaries)
    # Generated demo findings for user-testing and handoff, never hand-entered.
    from hedgewise.api import DEMO as API_DEMO
    from hedgewise.engine import apply_change
    cur=normalize(API_DEMO['current'],'current');prop=apply_change(cur,'XLK',40)
    report=audit(cur,prop,Assumptions(),'XLK')
    cuts=thresholds(cur,prop,Assumptions(),'XLK')
    shift=cuts['return_breakeven']['shift_to_help']*100 + .1
    dump(out/'demo_findings.json',{'base':report['base'],'verdict':report['verdict'],'action':report['action'],
         'thresholds':cuts,'test_slider_shift_pp':shift,
         'slider_result':run(cur,prop,Assumptions(return_shift=shift),'XLK')})
    if any(x['status']=='failed' for x in manifest['attempts']):
        raise SystemExit('Some variants failed; see manifest.json. All attempts retained.')


if __name__=='__main__':
    main()
