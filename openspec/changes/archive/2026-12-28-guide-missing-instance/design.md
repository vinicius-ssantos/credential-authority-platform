## Decisions
Check for the instance's containers before anything that needs its image. The task id stays alone on standard
output, so scripts that capture it keep working.
