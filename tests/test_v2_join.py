import csv
import io
import pytest
from src.join.left_join import plan_join, preview, export_csv


def cell(row, text, header=False, status='present'):
    return {'row_index':row,'text':text,'is_header':header,'text_status':status}

def table(oid, cols, rows):
    return {'table_id':oid,'row_count':rows,'columns':[{'column_index':i,'column_id':f'mentor:{oid}:{i}','header':h,'cells':cells} for i,(h,cells) in enumerate(cols)]}

def samples():
    source=table('s', [('K',[cell(0,'K',True),cell(1,' A '),cell(2,'A'),cell(3,None,status='json_null'),cell(4,'missing')]),('Value',[cell(0,'Value',True),cell(1,'x'),cell(2,'y'),cell(4,'z')])],5)
    target=table('t',[('K',[cell(0,'K',True),cell(1,'A'),cell(2,' A '),cell(3,None,status='json_null')]),('Value',[cell(0,'Value',True),cell(1,'one'),cell(2,'two'),cell(3,'null')])],4)
    return source,target

def test_join_duplicates_nulls_headers_and_original_text():
    s,t=samples();p=plan_join(s,t,0,0,[1]);assert p.estimated_rows==6
    rows=preview(p,20)
    assert [r['dest_1: Value'] for r in rows]==['one','two','one','two',None,None]
    assert rows[0]['source_0: K']==' A '
    assert len(preview(p,2))==2
    data=list(csv.reader(io.StringIO(export_csv(p))))
    assert len(data)==7 and data[0]==['source_0: K','source_1: Value','dest_1: Value']
    with pytest.raises(ValueError,match='limite'):
        export_csv(p,max_rows=5)

def test_join_invalid_columns_and_empty_attributes():
    s,t=samples()
    for key,attrs in ((99,[1]),(0,[]),(0,[99]),(0,[1,1])):
        with pytest.raises(ValueError): plan_join(s,t,key,0,attrs)

def test_mixed_row_header_cell_is_not_a_key():
    s=table('s',[('key',[cell(0,'header',True)]),('value',[cell(0,'keep')])],1)
    t=table('t',[('key',[cell(0,'header')]),('attr',[cell(0,'wrong')])],1)
    p=plan_join(s,t,0,0,[1]);assert p.estimated_rows==1
    assert preview(p)[0]['dest_1: attr'] is None
