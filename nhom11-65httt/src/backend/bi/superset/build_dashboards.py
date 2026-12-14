import argparse, getpass, json, os, sys, uuid
from urllib.parse import quote
from pathlib import Path
import requests

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parents[1]))
from bi.superset.dashboard_contract import (
    DASHBOARD_SLUG, DASHBOARD_TITLE, ANALYSIS_TABS, DASHBOARD_VIEWS, LEGACY_DASHBOARD_SLUGS,
)

DB = 'PhongTro BI Cloud'
ORIGIN = 'real'
COUNT='COUNT(DISTINCT listing_id)'
MED='PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_vnd_month)'

def metric(sql,label):
    return dict(expressionType='SQL',sqlExpression=sql,label=label,optionName='metric_'+uuid.uuid5(uuid.NAMESPACE_URL,sql+label).hex,hasCustomLabel=True)
def filt(col,val,op='IN'):
    return dict(clause='WHERE',expressionType='SIMPLE',subject=col,operator=op,comparator=val)
def spec(name,ds,typ,metrics=(),x=None,cols=(),extra=(),fmt=',.0f'):
    return dict(name=name,ds=ds,typ=typ,metrics=[metric(s,l) for s,l in metrics],x=x,cols=list(cols),extra=list(extra),fmt=fmt)
def k(name,ds,sql,fmt=',.0f'): return spec(name,ds,'big_number_total',[(sql,name.split(' – ',1)[-1])],fmt=fmt)
def rate(n): return f'1.0 * SUM(affordable_{n}m) / NULLIF(SUM(valid_price),0)'
P, A, Q, B = DASHBOARD_VIEWS
D1=[k('D1.01 – Tổng tin thuê theo phòng',P,COUNT),k('D1.02 – Tin có giá hợp lệ',P,'SUM(valid_price)'),k('D1.03 – Giá thuê phòng trung vị',P,MED),k('D1.04 – Phân vị giá 25% (P25)',P,'PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY rent_vnd_month)'),k('D1.05 – Phân vị giá 75% (P75)',P,'PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY rent_vnd_month)'),k('D1.06 – Giá/m² trung vị',P,'PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_per_m2)'),spec('D1.07 – Giá theo quận',P,'echarts_timeseries_bar',[(MED,'Giá trung vị'),('SUM(valid_price)','Số mẫu')],x='district',extra=[filt('valid_price',[1])]),spec('D1.08 – Phân bố giá',P,'echarts_timeseries_bar',[(COUNT,'Số tin')],x='price_range',extra=[filt('valid_price',[1])]),spec('D1.09 – Giá/m² theo quận',P,'echarts_timeseries_bar',[('PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_per_m2)','Giá/m² trung vị')],x='district'),spec('D1.10 – Danh sách phòng',P,'table',cols=['listing_id','district','room_type','rent_vnd_month','area_m2','rent_per_m2','source_name'])]
# Keep unlike units off the same axis; sample counts are available in the table.
D1[6]['metrics']=D1[6]['metrics'][:1]
D2=[k('D2.01 – Tổng tin thuê theo phòng',A,COUNT),k('D2.02 – Tin có giá hợp lệ',A,'SUM(valid_price)'),k('D2.03 – Phù hợp 3 triệu',A,'SUM(affordable_3m)'),k('D2.04 – Tỷ lệ phù hợp',A,rate(3),'.2%'),k('D2.05 – Độ phủ giá',A,'1.0 * SUM(valid_price)/NULLIF(COUNT(*),0)','.2%'),k('D2.06 – Thiếu giá',A,'COUNT(*) FILTER (WHERE rent_vnd_month IS NULL)'),spec('D2.07 – So sánh ngân sách',A,'echarts_timeseries_bar',[(rate(n),f'{n} triệu') for n in [2,3,4,5]],x='price_basis',fmt='.0%'),spec('D2.08 – Phù hợp ngân sách 3 triệu',A,'pie',[(COUNT,'Số tin')],x='affordable_3m',extra=[filt('valid_price',[1])]),spec('D2.09 – Khả năng chi trả theo quận',A,'echarts_timeseries_bar',[(rate(3),'Tỷ lệ phù hợp')],x='district',fmt='.0%'),spec('D2.10 – Phòng phù hợp',A,'table',cols=['listing_id','district','room_type','rent_vnd_month','area_m2','deposit_vnd'],extra=[filt('affordable_3m',[1])])]
D3=[k('D3.01 – Tổng tin trong đợt',Q,COUNT),k('D3.02 – Thiếu giá',Q,'SUM(missing_price)'),k('D3.03 – Nghi trùng',Q,'SUM(suspected_duplicate)'),k('D3.04 – Tỷ lệ nhập thành công',B,'1.0 * SUM(accepted_rows)/NULLIF(SUM(total_rows),0)','.2%'),k('D3.05 – Lỗi nhập liệu',B,'SUM(error_count)'),spec('D3.06 – Tỷ lệ thiếu dữ liệu',Q,'echarts_timeseries_bar',[(f'AVG({c})',l) for c,l in [('missing_price','Giá'),('missing_area','Diện tích'),('missing_address','Địa chỉ'),('missing_district','Quận'),('missing_fee_info','Phí')]],x='data_origin',fmt='.0%'),spec('D3.07 – Chất lượng vị trí',Q,'pie',[(COUNT,'Số tin')],x='geo_confidence'),spec('D3.08 – Độ mới theo nguồn',Q,'echarts_timeseries_bar',[('AVG(freshness_hours)','Số giờ')],x='source_name'),spec('D3.09 – Kết quả nhập batch',B,'echarts_timeseries_bar',[('SUM(accepted_rows)','Thành công'),('SUM(rejected_rows)','Từ chối')],x='batch_id'),spec('D3.10 – Nhật ký nhập liệu',B,'table',cols=['batch_id','dataset_version','import_status','total_rows','accepted_rows','rejected_rows','acceptance_rate','error_count','imported_at'])]

class API:
    def __init__(self,url,user,password):
        self.url=url.rstrip('/')+'/api/v1'; self.s=requests.Session()
        r=self.call('POST','/security/login',json=dict(username=user,password=password,provider='db',refresh=True))
        self.s.headers['Authorization']='Bearer '+r['access_token']
        self.s.headers['X-CSRFToken']=self.call('GET','/security/csrf_token/')['result']
        self.s.headers['Referer']=url.rstrip('/')+'/'
    def call(self,method,path,**kw):
        r=self.s.request(method,self.url+path,timeout=90,**kw)
        if not r.ok: raise RuntimeError(f'{method} {path}: HTTP {r.status_code}' + ('' if path.startswith('/database') or path.startswith('/security') else ': '+r.text[:1500]))
        return r.json()
    def all(self,path):
        out=[]; page=0
        while True:
            r=self.call('GET',path,params={'q':f'(page:{page},page_size:100)'})
            rows=r['result']; out+=rows
            if not rows or len(out)>=r.get('count',len(out)): return out
            page+=1
    def upsert(self,path,existing,payload):
        if existing:
            self.call('PUT',f'{path}{existing["id"]}',json=payload); return existing['id']
        return self.call('POST',path,json=payload)['id']

def form(c,ds):
    filters=[filt('data_origin',[ORIGIN])]+c['extra']
    if c['ds'] in [P,A]: filters.append(filt('price_basis',['room']))
    f=dict(datasource=f'{ds}__table',viz_type=c['typ'],adhoc_filters=filters,time_range='No filter',row_limit=1000,color_scheme='supersetColors',number_format=c['fmt'],y_axis_format=c['fmt'],show_legend=True,show_value=True)
    if c['typ']=='big_number_total': f.update(metric=c['metrics'][0],y_axis_format=c['fmt'],subheader='')
    elif c['typ']=='table': f.update(query_mode='raw',all_columns=c['cols'],order_by_cols=[],page_length=15,include_search=True)
    elif c['typ']=='pie': f.update(metric=c['metrics'][0],groupby=[c['x']],donut=True,show_labels=True,label_type='key_percent')
    else: f.update(x_axis=c['x'],metrics=c['metrics'],groupby=[],orientation='vertical',x_axis_sort_asc=True,show_value=True,stack=None)
    return f

def chart_groups():
    return (
        (ANALYSIS_TABS[0], D1, [[0, 1, 2], [3, 4, 5], [6, 7], [8], [9]]),
        (ANALYSIS_TABS[1], D2, [[0, 1, 2], [3, 4, 5], [6], [7, 8], [9]]),
        (ANALYSIS_TABS[2], D3, [[0, 1, 2], [3, 4], [5], [6, 7], [8], [9]]),
    )


def layout(charts):
    """Superset v2 layout with three native tabs and all 30 chart nodes."""
    tabs_id = 'TABS-analysis'
    positions = {
        'DASHBOARD_VERSION_KEY': 'v2',
        'ROOT_ID': {'id': 'ROOT_ID', 'type': 'ROOT', 'children': ['GRID_ID']},
        'GRID_ID': {'id': 'GRID_ID', 'type': 'GRID', 'parents': ['ROOT_ID'], 'children': [tabs_id]},
        'HEADER_ID': {'id': 'HEADER_ID', 'type': 'HEADER', 'meta': {'text': DASHBOARD_TITLE}},
        tabs_id: {'id': tabs_id, 'type': 'TABS', 'parents': ['ROOT_ID', 'GRID_ID'], 'children': [], 'meta': {}},
    }
    offset = 0
    for section, definitions, rows in chart_groups():
        tab_id = 'TAB-' + section['id']
        parents = ['ROOT_ID', 'GRID_ID', tabs_id]
        positions[tabs_id]['children'].append(tab_id)
        positions[tab_id] = {
            'id': tab_id, 'type': 'TAB', 'parents': parents, 'children': [],
            'meta': {'text': section['title'], 'defaultText': 'Tab title', 'placeholder': 'Tab title'},
        }
        for number, row in enumerate(rows):
            row_id = f"ROW-{section['id']}-{number}"
            row_parents = parents + [tab_id]
            positions[tab_id]['children'].append(row_id)
            positions[row_id] = {'id': row_id, 'type': 'ROW', 'parents': row_parents,
                                 'children': [], 'meta': {'background': 'BACKGROUND_TRANSPARENT'}}
            for index in row:
                chart_id, name, chart_uuid, chart_type = charts[offset + index]
                key = f'CHART-{chart_id}'
                positions[row_id]['children'].append(key)
                positions[key] = {
                    'id': key, 'type': 'CHART', 'parents': row_parents + [row_id], 'children': [],
                    'meta': {'chartId': chart_id, 'sliceName': name, 'uuid': chart_uuid,
                             'width': 12 // len(row),
                             'height': 18 if chart_type == 'big_number_total' else 50 if chart_type == 'table' else 40},
                }
        offset += len(definitions)
    return positions


def native_filters(datasets, charts):
    """Shared column filters span listing datasets; audit charts retain whole-batch scope."""
    definitions = D1 + D2 + D3
    excluded = [chart[0] for chart, definition in zip(charts, definitions) if definition['ds'] == B]
    filters = []
    for column, label in [('district', 'Khu vực'), ('source_name', 'Nguồn'), ('room_type', 'Loại phòng')]:
        filters.append({
            'id': 'NATIVE_FILTER-' + uuid.uuid5(uuid.NAMESPACE_URL, DASHBOARD_SLUG + column).hex,
            'name': label, 'filterType': 'filter_select', 'type': 'NATIVE_FILTER',
            'targets': [{'datasetId': datasets[P], 'column': {'name': column}}],
            'defaultDataMask': {'extraFormData': {}, 'filterState': {}},
            'controlValues': {'multiSelect': True, 'enableEmptyFilter': False,
                              'searchAllOptions': False, 'inverseSelection': False},
            'cascadeParentIds': [], 'scope': {'rootPath': ['ROOT_ID'], 'excluded': excluded},
            'description': 'Áp dụng trên các tab có cột tương ứng; nhật ký nhập giữ phạm vi toàn đợt.',
        })
    return filters


def deploy_dashboard(api, datasets):
    existing_dashboards = api.all('/dashboard/')
    existing_charts = api.all('/chart/')
    legacy = {item['slug']: item for item in existing_dashboards if item.get('slug') in LEGACY_DASHBOARD_SLUGS}
    owned = {}
    for slug, dashboard in legacy.items():
        detail = api.call('GET', f"/dashboard/{dashboard['id']}")['result']
        positions = detail.get('position_json') or '{}'
        positions = json.loads(positions) if isinstance(positions, str) else positions
        owned[slug] = {node.get('meta', {}).get('chartId') for node in positions.values()
                       if isinstance(node, dict) and node.get('type') == 'CHART'}
    primary = legacy.get(DASHBOARD_SLUG)
    payload = {'dashboard_title': DASHBOARD_TITLE, 'slug': DASHBOARD_SLUG}
    if primary is None:
        payload['published'] = False
    dashboard_id = api.upsert('/dashboard/', primary, payload)
    all_owned = set().union(*owned.values()) if owned else set()
    charts = []
    for section_number, (_, definitions, _) in enumerate(chart_groups()):
        section_owned = owned.get(LEGACY_DASHBOARD_SLUGS[section_number], set())
        for definition in definitions:
            name = definition['name']
            code, label = name.split(' – ', 1)
            matches = [chart for chart in existing_charts
                       if chart['id'] in all_owned and chart['slice_name'].startswith(code + ' – ')]
            if not matches:
                old_label = {
                    'Tổng tin thuê theo phòng': 'Tổng tin đăng', 'Tin có giá hợp lệ': 'Giá hợp lệ',
                    'Giá thuê phòng trung vị': 'Giá trung vị', 'Phân vị giá 25% (P25)': 'P25',
                    'Phân vị giá 75% (P75)': 'P75', 'Tổng tin trong đợt': 'Tổng tin hiện tại',
                }.get(label, label)
                matches = [chart for chart in existing_charts
                           if (chart['id'] in section_owned and chart['slice_name'] in {label, old_label})
                           or chart['slice_name'] == '[PhongTro Auto] ' + name]
            if len(matches) > 1:
                raise RuntimeError('Duplicate chart: ' + code)
            previous = matches[0] if matches else None
            memberships = {dashboard_id}
            if previous:
                detail = api.call('GET', f"/chart/{previous['id']}")['result']
                memberships.update(item['id'] if isinstance(item, dict) else int(item)
                                   for item in detail.get('dashboards', []))
                memberships.update(legacy[slug]['id'] for slug, ids in owned.items() if previous['id'] in ids)
            chart_id = api.upsert('/chart/', previous, {
                'slice_name': name, 'viz_type': definition['typ'], 'datasource_id': datasets[definition['ds']],
                'datasource_type': 'table', 'params': json.dumps(form(definition, datasets[definition['ds']]), ensure_ascii=False),
                'dashboards': sorted(memberships),
            })
            detail = api.call('GET', f'/chart/{chart_id}')['result']
            charts.append((chart_id, name, detail.get('uuid', ''), definition['typ']))
            print('Chart', chart_id, name, flush=True)
    metadata = {
        'native_filter_configuration': native_filters(datasets, charts), 'refresh_frequency': 0,
        'timed_refresh_immune_slices': [], 'expanded_slices': {}, 'label_colors': {},
        'color_scheme': 'supersetColors', 'cross_filters_enabled': False,
    }
    css = (BASE / 'dashboard.css').read_text(encoding='utf-8').replace('ACCENT_COLOR', '#146b62')
    api.call('PUT', f'/dashboard/{dashboard_id}', json={
        'dashboard_title': DASHBOARD_TITLE, 'position_json': json.dumps(layout(charts), ensure_ascii=False),
        'json_metadata': json.dumps(metadata, ensure_ascii=False), 'css': css, 'published': True,
    })
    for slug in LEGACY_DASHBOARD_SLUGS[1:]:
        if slug in legacy:
            api.call('PUT', f"/dashboard/{legacy[slug]['id']}", json={'published': False})
    return dashboard_id


def main():
    parser = argparse.ArgumentParser(description='Build one market dashboard with three Superset tabs')
    parser.add_argument('--url', default='http://localhost:8089')
    parser.add_argument('--user', default='admin')
    parser.add_argument('--export', action='store_true')
    parser.add_argument('--bootstrap', action='store_true', help='Create missing database connection and datasets')
    parser.add_argument('--mode', choices=['cloud'], default='cloud')
    parser.add_argument('--batch-history', action='store_true', help='Use real published collection batches')
    args = parser.parse_args()
    if not args.batch_history:
        parser.error('Use --mode cloud --batch-history for the unified dashboard')
    api = API(args.url, args.user, os.getenv('SUPERSET_PASSWORD') or getpass.getpass('Superset password: '))
    databases = [item for item in api.all('/database/') if item['database_name'] == DB]
    if not databases and args.bootstrap:
        from bi.database_config import load_database_config
        config = load_database_config(legacy_file=BASE.parent / '.env.reader')
        uri = (f"postgresql+psycopg2://{quote(config['user'], safe='')}:{quote(config['password'], safe='')}"
               f"@{config['host']}:{config['port']}/{quote(config['dbname'], safe='')}?sslmode=require")
        api.call('POST', '/database/', json={'database_name': DB, 'sqlalchemy_uri': uri})
        databases = [item for item in api.all('/database/') if item['database_name'] == DB]
    if len(databases) != 1:
        raise RuntimeError('Expected exactly one database named ' + DB)
    database_id = databases[0]['id']
    datasets = {}
    for dataset in api.all('/dataset/'):
        database = dataset.get('database') or {}
        if (dataset.get('schema') == 'analytics' and isinstance(database, dict)
                and (database.get('database_name') == DB or database.get('id') == database_id)):
            datasets[dataset['table_name']] = dataset['id']
    if args.bootstrap:
        for table in sorted(set(DASHBOARD_VIEWS) - datasets.keys()):
            datasets[table] = api.call('POST', '/dataset/', json={
                'database': database_id, 'schema': 'analytics', 'table_name': table})['id']
    missing = set(DASHBOARD_VIEWS) - datasets.keys()
    if missing:
        raise RuntimeError(f'Missing datasets: {missing}')
    dashboard_id = deploy_dashboard(api, datasets)
    print('Dashboard:', args.url.rstrip('/') + '/superset/dashboard/' + DASHBOARD_SLUG + '/')
    if args.export:
        destination = BASE / 'exports'
        destination.mkdir(exist_ok=True)
        response = api.s.get(api.url + '/dashboard/export/', params={'q': f'!({dashboard_id})'}, timeout=120)
        response.raise_for_status()
        if not response.content.startswith(b'PK'):
            raise RuntimeError('Export did not return ZIP')
        (destination / 'phongtro_dashboard_cloud.zip').write_bytes(response.content)
        print('Export saved; inspect for secrets before committing.')


if __name__ == '__main__':
    main()
