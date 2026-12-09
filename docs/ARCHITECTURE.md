# Engineering foundation

The browser requests the Next.js status page. Its server component calls FastAPI over HTTP with a deadline. The API owns dependency credentials and fans out two independent checks. PostgreSQL answers SELECT 1, and Redis answers PING. The response contains one availability flag per dependency. The page fetches again on refresh.

The API and web application run on the Windows host. Compose runs the stateful services on loopback ports. PostgreSQL uses a named volume. Redis is disposable at this stage. Structured request events contain a generated identifier, HTTP method, duration and outcome. The identifier also travels back in the response header.

Future domain modules will share one application deployment. Workers will call the same application services from a separate process. Workspace authorization belongs at service and persistence boundaries. Phase 1 introduces that boundary before storing enterprise records.
