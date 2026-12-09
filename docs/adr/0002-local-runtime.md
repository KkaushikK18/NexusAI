# 0002 · Run applications on the host

Accepted for Phase 0. Host processes support fast reload and debugging on the 8 GB Windows machine. Compose provides reproducible database and cache services with explicit memory limits. This requires local Python and Node toolchains. Lockfiles and CI constrain dependency drift. The dependency ports bind to loopback because this profile is for single-user development.
