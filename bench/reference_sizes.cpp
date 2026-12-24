// Standalone ABI measurement for the pinned x86-64 single-precision CPU reference.
#include "model/model.h"
#include "score/vina.h"
#include <iostream>

int main() {
    std::cout << sizeof(Real) << ' ' << sizeof(int) << ' ' << sizeof(FixMol)
              << ' ' << sizeof(FixParamVina) << ' ' << sizeof(FlexPose)
              << ' ' << sizeof(FlexTopo) << ' ' << sizeof(FlexParamVina)
              << ' ' << sizeof(FlexPoseGradient) << ' ' << sizeof(FlexPoseHessian)
              << ' ' << sizeof(FlexForce) << '\n';
}
