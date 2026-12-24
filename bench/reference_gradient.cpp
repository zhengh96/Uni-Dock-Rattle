// Standalone regression probe for the upstream CPU search objective only.
#include "cpu/score_cpu.h"
#include <cmath>
#include <cstdio>

static bool test_pair(Real ax, Real ay, bool expect_cap) {
    Real ligand[] = {0, 0, 0, 1, 0, 0};
    Real receptor[] = {ax, ay, 0};
    int lt[] = {VN_TYPE_N_D, VN_TYPE_H}, rt[] = {VN_TYPE_O_A};
    FlexPose pose{};
    pose.coords = ligand;
    FlexTopo topology{};
    topology.natom = 2;
    FlexParamVina params{};
    params.atom_types = lt;
    FixMol fixed{};
    fixed.coords = receptor;
    fixed.natom = 1;
    FixParamVina fixed_params{};
    fixed_params.atom_types = rt;
    auto &c = g_cpu_constants;
    build_bonded_h_topo(params.bonded_h_topo, ligand, lt, 2);
    build_spatial_grid(c.receptor_grid, receptor, rt, 1, c.atp, c.vdw_radii);
    Real gradient[6]{};
    auto energy = [&](Real y) {
        ligand[4] = y;
        return cal_e_f_cpu(&pose, topology, fixed, params, fixed_params, gradient);
    };
    const double value = energy(0);
    const double reported = gradient[4];
    // Invert E = 10 u/(10 + u) to evaluate the chain factor at the returned E.
    const double factor = value <= 0 ? 1 : std::pow(1 - value / 10, 2);
    bool ok = (value > 0) == expect_cap && std::abs(reported) > 0.05;
    for (Real h : {Real(0.004), Real(0.002), Real(0.001)}) {
        const double plus = energy(h);
        const double minus = energy(-h);
        const double fd = (plus - minus) / (2 * h);
        std::printf("%.3f,%.3f,%.4f,%.9g,%.9g,%.9g,%.9g\n",
                    double(ax), double(ay), double(h), value, reported, fd, reported * factor);
        ok = ok && std::abs(fd - reported * factor) < 0.0005;
        if (expect_cap) ok = ok && std::abs(fd - reported) > 0.05;
    }
    free_spatial_grid(c.receptor_grid);
    free_bonded_h_topo(params.bonded_h_topo);
    return ok;
}

int main() {
    AtomTypeProps props{};
    init_default_atom_type_props(props);
    DockParam param{};
    param.box.x_lo = param.box.y_lo = param.box.z_lo = -10;
    param.box.x_hi = param.box.y_hi = param.box.z_hi = 10;
    init_constants_cpu(param, props);
    std::puts("acceptor_x,acceptor_y,step,energy,gradient_hy,central_difference,with_chain_factor");
    const bool cap = test_pair(1.6, 1.2, true);
    const bool control = test_pair(2.15, 2.1, false);
    return cap && control ? 0 : 1;
}
