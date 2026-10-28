# Static Fetch Validation Tool
## Cordell Bonnieux, Paul Atwal, Aiden de Vaal

### Motivation and problem statement:
For JavaScript (JS) and Typescript (TS) applications, fetch() requests can fail because an application’s request data may not match the server’s data policies. These data mismatches can lead to errors that may not be found until runtime; this leaves developers to determine whether a correction requires changes to the client, server, or deployment configuration. Therefore, we propose a tool that will search an application’s JS/TS files for functions containing fetch() calls. The tool will attempt fetch() calls and log the responses for each. If the fetch() call’s promise returns successfully the tool will then analyze the function and the returned data. If any properties go unused, or if the function expects properties which aren’t present, then this will also be logged.

