
import sqlite3
conn = sqlite3.connect('qc_planner.db')
conn.row_factory = sqlite3.Row
cur = conn.cursor()
print('ALLOCATIONS FOR AR-1001 and AR-1002:')
rows = cur.execute('SELECT s.id, s.ar_number, t.test_name FROM samples s JOIN test_allocations t ON s.id = t.sample_id WHERE s.ar_number IN (\'AR-1001\', \'AR-1002\')').fetchall()
for r in rows: print(dict(r))
print('Total Allocations:', len(rows))

