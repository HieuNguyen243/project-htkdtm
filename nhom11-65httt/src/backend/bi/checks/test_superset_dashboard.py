"""Regression checks for native tabs and migration from the three old dashboards."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bi.superset import build_dashboards as builder
from bi.superset.dashboard_contract import ANALYSIS_TABS, DASHBOARD_SLUG, LEGACY_DASHBOARD_SLUGS


class DashboardAPI:
    def __init__(self, legacy=False):
        self.dashboards = {}
        self.charts = {}
        self.calls = []
        self.fail_chart = None
        if legacy:
            for number, (_, definitions, _) in enumerate(builder.chart_groups(), start=1):
                positions = {}
                for offset, definition in enumerate(definitions):
                    identifier = number * 100 + offset
                    name = definition['name'].split(' – ', 1)[1]
                    if name == 'Tổng tin trong đợt':
                        name = 'Tổng tin hiện tại'
                    self.charts[identifier] = {
                        'id': identifier, 'slice_name': name, 'dashboards': [{'id': number}, {'id': 999}],
                        'uuid': f'chart-{identifier}',
                    }
                    positions[f'CHART-{identifier}'] = {'type': 'CHART', 'meta': {'chartId': identifier}}
                self.dashboards[number] = {
                    'id': number, 'slug': LEGACY_DASHBOARD_SLUGS[number - 1],
                    'published': True, 'position_json': json.dumps(positions),
                }

    def all(self, path):
        source = self.dashboards if path == '/dashboard/' else self.charts
        return deepcopy(list(source.values()))

    def call(self, method, path, **kwargs):
        self.calls.append((method, path, deepcopy(kwargs)))
        resource, identifier = path.strip('/').split('/')
        source = self.dashboards if resource == 'dashboard' else self.charts
        identifier = int(identifier)
        if method == 'GET':
            return {'result': deepcopy(source[identifier])}
        source[identifier].update(deepcopy(kwargs['json']))
        return {'result': deepcopy(source[identifier])}

    def upsert(self, path, previous, payload):
        source = self.dashboards if path == '/dashboard/' else self.charts
        if path == '/chart/' and payload['slice_name'].startswith(self.fail_chart or '__never__'):
            raise RuntimeError('Simulated interrupted deployment')
        identifier = previous['id'] if previous else max(source, default=0) + 1
        source.setdefault(identifier, {'id': identifier, 'uuid': f'uuid-{identifier}'})
        source[identifier].update(deepcopy(payload))
        return identifier


def datasets():
    return {view: number for number, view in enumerate(builder.DASHBOARD_VIEWS, start=9)}


def verify_dashboard(api, identifier):
    dashboard = api.dashboards[identifier]
    assert dashboard['slug'] == DASHBOARD_SLUG and dashboard['published']
    positions = json.loads(dashboard['position_json'])
    tabs = positions[positions['GRID_ID']['children'][0]]
    assert tabs['type'] == 'TABS' and len(tabs['children']) == 3
    assert [positions[key]['meta']['text'] for key in tabs['children']] == [tab['title'] for tab in ANALYSIS_TABS]
    chart_nodes = [node for node in positions.values() if isinstance(node, dict) and node.get('type') == 'CHART']
    assert len(chart_nodes) == len({node['meta']['chartId'] for node in chart_nodes}) == 30
    for key, node in positions.items():
        if not isinstance(node, dict):
            continue
        for child in node.get('children', []):
            assert child in positions and positions[child]['parents'] == node.get('parents', []) + [key]
    metadata = json.loads(dashboard['json_metadata'])
    audit = {chart['id'] for chart in api.charts.values() if chart['datasource_id'] == datasets()[builder.B]}
    assert len(audit) == 4
    for native in metadata['native_filter_configuration']:
        assert set(native['scope']['excluded']) == audit
        assert native['scope']['rootPath'] == ['ROOT_ID']
        assert native['targets'][0]['datasetId'] == datasets()[builder.P]
    for chart in api.charts.values():
        form = json.loads(chart['params'])
        predicates = {item['subject']: item['comparator'] for item in form['adhoc_filters']}
        assert predicates['data_origin'] == ['real'] and 'batch_id' not in predicates
        if chart['datasource_id'] in {datasets()[builder.P], datasets()[builder.A]}:
            assert predicates['price_basis'] == ['room']


def test_new_dashboard_has_three_native_tabs_and_thirty_unique_charts():
    api = DashboardAPI()
    identifier = builder.deploy_dashboard(api, datasets())
    assert len(api.dashboards) == 1
    verify_dashboard(api, identifier)
    ids = set(api.charts)
    assert builder.deploy_dashboard(api, datasets()) == identifier
    assert set(api.charts) == ids and len(api.dashboards) == 1
    verify_dashboard(api, identifier)


def test_migration_reuses_chart_ids_and_separates_equal_chart_titles():
    api = DashboardAPI(legacy=True)
    original_ids = set(api.charts)
    identifier = builder.deploy_dashboard(api, datasets())
    assert identifier == 1 and set(api.charts) == original_ids
    verify_dashboard(api, identifier)
    assert not api.dashboards[2]['published'] and not api.dashboards[3]['published']
    assert api.charts[100]['slice_name'].startswith('D1.01')
    assert api.charts[200]['slice_name'].startswith('D2.01')
    assert api.charts[100]['datasource_id'] != api.charts[200]['datasource_id']
    assert all(999 in [d['id'] if isinstance(d, dict) else d for d in chart['dashboards']]
               for chart in api.charts.values())
    builder.deploy_dashboard(api, datasets())
    assert set(api.charts) == original_ids


def test_interrupted_migration_keeps_old_dashboards_published_and_can_resume():
    api = DashboardAPI(legacy=True)
    original_ids = set(api.charts)
    api.fail_chart = 'D2.05'
    with pytest.raises(RuntimeError, match='interrupted'):
        builder.deploy_dashboard(api, datasets())
    assert all(api.dashboards[i]['published'] for i in (1, 2, 3))
    api.fail_chart = None
    identifier = builder.deploy_dashboard(api, datasets())
    verify_dashboard(api, identifier)
    assert set(api.charts) == original_ids
