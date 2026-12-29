"""Python 3, SQLite. Crash after local commit or after a receiver commit."""
import sqlite3

def simulate(fail_at):
    src = sqlite3.connect(":memory:")
    dst = sqlite3.connect(":memory:")
    src.executescript("""
        CREATE TABLE catalog(id TEXT PRIMARY KEY, rev INTEGER, title TEXT);
        INSERT INTO catalog VALUES ('P7', 8, 'old');
        CREATE TABLE outbox(id TEXT, rev INTEGER, title TEXT,
                            sent INTEGER DEFAULT 0, PRIMARY KEY(id, rev));
    """)
    dst.executescript("""
        CREATE TABLE applied(id TEXT, rev INTEGER, PRIMARY KEY(id, rev));
        CREATE TABLE stats(writes INTEGER);
        INSERT INTO stats VALUES (0);
    """)

    def scan(title):
        with src:
            rev, old = src.execute(
                "SELECT rev, title FROM catalog WHERE id='P7'").fetchone()
            if old == title:
                return
            src.execute("UPDATE catalog SET rev=?, title=? WHERE id='P7'",
                        (rev + 1, title))
            src.execute("INSERT INTO outbox(id,rev,title) VALUES ('P7',?,?)",
                        (rev + 1, title))

    def deliver(lost_ack):
        rows = src.execute("SELECT id,rev FROM outbox WHERE sent=0").fetchall()
        for key in rows:
            with dst:
                inserted = dst.execute(
                    "INSERT OR IGNORE INTO applied VALUES (?,?)", key)
                if inserted.rowcount:
                    dst.execute("UPDATE stats SET writes=writes+1")
            if not lost_ack:
                with src:
                    src.execute("UPDATE outbox SET sent=1 WHERE id=? AND rev=?", key)
        return len(rows)

    scan("new")
    calls = 0 if fail_at == "before_send" else deliver(fail_at == "lost_ack")
    scan("new")
    calls += deliver(False)
    writes = dst.execute("SELECT writes FROM stats").fetchone()[0]
    pending = src.execute("SELECT count(*) FROM outbox WHERE sent=0").fetchone()[0]
    print(fail_at, "sends", calls, "writes", writes, "pending", pending)
    assert (calls, writes, pending) == (1 + (fail_at == "lost_ack"), 1, 0)
    src.close()
    dst.close()

if __name__ == "__main__":
    for fault in ("normal", "before_send", "lost_ack"):
        simulate(fault)
