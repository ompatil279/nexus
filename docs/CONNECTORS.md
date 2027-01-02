# Operating the Integration Hub

Apply migration 028. Set NEXUS_CONNECTOR_DIR to an absolute path on the API host outside the checkout. Mount this directory read-only from your secret manager. Give only the API service account read access. Use a separate directory per project UUID and a file named after the adapter, such as postgres.json. No credential entry or retrieval is available through the browser.

Use a distinct, least-privilege account or short-lived token per project. Set scope to the exact access label in the table below. Set version to a nonempty deployment identifier. Changing any configuration value invalidates consent. Scope labels are operator declarations. Review actual grants at the provider before connecting.

| Adapter | Additional JSON fields |
|---|---|
| HTTP providers | token, supplied by the operator |
| Trello | token and key |
| REST and models | token and url, pointing to an approved HTTPS endpoint returning a JSON array or an object with a data array for models |
| PostgreSQL | dsn with a read-only login and verified TLS outside loopback |
| MySQL | host, user, password, database with a trusted TLS certificate |
| MongoDB | dsn including the database name, with verified TLS |
| AWS | access, secret and optional session credentials |
| Webhooks | key with at least 32 random bytes encoded as a string |

Network policy should allow only approved provider hosts. Select a connection in a project as owner or administrator, inspect the requested scope, authorize and connect. Sync now reads a single response and stores the count. A count is not necessarily a total. No email bodies or documents are imported. The implementation does not refresh OAuth credentials. A provider denial stops further reads until reconnection. Revoke access disables the NEXUS grant and clears its count. To deauthorize at the source, also revoke the provider token. A running request may finish before revocation takes the lock.

## Incoming delivery format

Send a POST to /hooks/{workspace_uuid}/{project_uuid} on the API over HTTPS. Provide X-Nexus-Time in Unix seconds, X-Nexus-Delivery as a fresh UUID and X-Nexus-Signature as lowercase hexadecimal HMAC-SHA256 using the UTF-8 key and the following bytes.

```python
prefix = f"{workspace_uuid}.{project_uuid}.{timestamp}.{delivery_uuid}.".encode()
signature = hmac.digest(key.encode(), prefix + raw_body, "sha256").hex()
```

Use canonical lowercase UUIDs. Maximum signed message length is 65,536 bytes. Clocks must agree within five minutes. A new authenticated ID increments the count once. Duplicate IDs return HTTP 409, even after reconnection. The system stores delivery IDs and timestamps only. This is the NEXUS webhook format. Native third-party webhook signatures require a translating gateway.

## Verification matrix

The live column refers to a disposable local database and signed test deliveries. External accounts were not connected. Fixture tests use HTTP transports or database client doubles.

| ID | Adapter | Read | Scope label | Evidence |
|---|---|---|---|---|
| github | GitHub | repositories | metadata:read | Fixture |
| gitlab | GitLab | projects | read_api | Fixture |
| gmail | Gmail | labels | gmail.labels | Fixture |
| outlook | Outlook | mail folders | Mail.ReadBasic | Fixture |
| slack | Slack | public channels | channels:read | Fixture |
| teams | Teams | joined teams | Team.ReadBasic.All | Fixture |
| drive | Google Drive | files | drive.metadata.readonly | Fixture |
| onedrive | OneDrive | root entries | Files.Read | Fixture |
| dropbox | Dropbox | root entries | files.metadata.read | Fixture |
| notion | Notion | shared pages | read content | Fixture |
| trello | Trello | boards | read | Fixture |
| asana | Asana | workspaces | workspaces:read | Fixture |
| gcal | Google Calendar | calendars | calendar.calendarlist.readonly | Fixture |
| ocal | Outlook Calendar | calendars | Calendars.ReadBasic | Fixture |
| docs | Google Docs | documents | drive.metadata.readonly | Fixture |
| office | Microsoft Office | Word documents | Files.Read | Fixture |
| azure | Azure | subscriptions | subscriptions/read | Fixture |
| gcp | Google Cloud | projects | cloud-platform.read-only | Fixture |
| rest | REST API | records | read | Fixture |
| models | External models | models | models:read | Fixture |
| webhook | Webhooks | accepted events | signed delivery | Signed API delivery |
| postgres | PostgreSQL | visible tables | information_schema | Live PostgreSQL |
| mysql | MySQL | visible tables | information_schema | Fixture |
| mongo | MongoDB | collections | listCollections | Fixture |
| aws | AWS | buckets | s3:ListAllMyBuckets | Fixture |
