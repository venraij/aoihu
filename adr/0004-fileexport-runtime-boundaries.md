# ADR 0004: FileExport runtime boundaries

Status: proposed

Context: FileExport runs on a car with Qt 5.1/WinCE, a 768×1024 touch UI,
and inbound TCP connections that may arrive while another request is active.

Decision: keep the C++ model/exporter/HTTP backend and QML frontend. USB export
uses cooperative 16 KiB chunks with progress/cancel; HTTP uses one response
state per socket. CeFirewallManager.exe owns the inbound TCP permit rule and
FirewallManager exposes its status. Do not add QtConcurrent or a second WFP
implementation.

Consequences: no worker-thread dependency; cancelled partial USB output is
removed; HTTP status is visible; the real-car firewall/USB pass is required
because the generic WinCE VM cannot prove WFP or removable-media behavior.
