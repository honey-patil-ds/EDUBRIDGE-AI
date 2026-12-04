# Backup and recovery

The repository does not yet configure automated PostgreSQL or object-storage backups. Before production, define encrypted backups, retention, access controls, recovery objectives and periodic restoration drills. Keep backup credentials separate from application credentials and record restoration evidence.

The current SQLite file is development data only and is not a production backup strategy.
