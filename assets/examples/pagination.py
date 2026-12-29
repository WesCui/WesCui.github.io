"""Two readers, same seven records, one insert or delete between pages."""
import sqlite3

def scan(change):
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE items(id INTEGER PRIMARY KEY, created INTEGER NOT NULL);
        CREATE INDEX by_time ON items(created DESC, id DESC);
        INSERT INTO items VALUES (7,30),(6,20),(5,20),(4,20),(3,10),(2,10),(1,10);
    """)
    def page(where="", params=(), offset=0):
        sql = ("SELECT created,id FROM items " + where +
               " ORDER BY created DESC,id DESC LIMIT 3 OFFSET ?")
        return db.execute(sql, (*params, offset)).fetchall()
    first = page()
    if change == "insert":
        db.execute("INSERT INTO items VALUES (8,40)")
    if change == "delete":
        db.execute("DELETE FROM items WHERE id=7")
    by_offset = page(offset=3)
    by_cursor = page("WHERE (created,id) < (?,?)", first[-1])
    time_only = page("WHERE created < ?", (first[-1][0],))
    def ids(rows):
        return [r[1] for r in rows]
    print(change, ids(first), ids(by_offset), ids(by_cursor), ids(time_only))
    assert ids(by_cursor) == [4, 3, 2]
    assert ids(time_only) == [3, 2, 1]
    assert ids(by_offset) == {"none": [4,3,2], "insert": [5,4,3],
                              "delete": [3,2,1]}[change]
    db.close()

if __name__ == "__main__":
    for change in ("none", "insert", "delete"):
        scan(change)
