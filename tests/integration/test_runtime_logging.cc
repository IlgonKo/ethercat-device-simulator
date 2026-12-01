#include "diagnostics/logging.h"
int main() {
    for(auto category:{"SYSTEM","DEVICE","DEBUG"})
        softesc::logging::emit(category,"Test","hello\nworld",{{"slave",2}});
}
