#ifndef AX_PARALLEL_H
#define AX_PARALLEL_H
#include <stdbool.h>
#include <stddef.h>
#define AX_TEAM_MAX_WORKERS 32u
/* Internal, synchronous, caller-exclusive teams. Caller included in worker
 * count. NULL team is the serial path; successful creation may return NULL on
 * setup failure. Callback must not re-enter its team. Caller owns its context
 * until run returns. Compiler must establish independent, nontrapping work
 * first. */
typedef struct ax_team ax_team;
typedef void (*ax_range_fn)(size_t begin, size_t end, void *context);
bool ax_team_create(unsigned requested, ax_team **out);
unsigned ax_team_size(const ax_team *team);
bool ax_team_run(ax_team *team, size_t count, ax_range_fn fn, void *context);
void ax_team_destroy(ax_team *team);
#endif
