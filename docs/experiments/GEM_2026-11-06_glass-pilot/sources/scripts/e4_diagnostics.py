"""SI-unit P1 reaction/flux audit and conditional static sensitivity, not gate validation."""

import hashlib
import itertools
import json
from pathlib import Path
import re

import numpy as np
from scipy.constants import e, epsilon_0, h
from scipy.linalg import eigh, eigh_tridiagonal
from scipy.optimize import linear_sum_assignment
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

from validate_e3_geometry import read_mesh


def read_table(path):
    return np.atleast_2d(np.loadtxt(path, delimiter=",", skiprows=1))


def solve_p1(points_m, tets, epsilon_r, ground_nodes, terminals, terminal_faces):
    """Conservative reactions and direct field flux from one independent P1 solve.

    Mesh indices are zero-based; excitation is exactly one physical volt.
    No Palace matrix or fitted scaling appears in assembly or boundary conditions.
    """
    points = points_m[tets]
    jacobian = points[:, 1:] - points[:, 0:1]
    determinant = np.linalg.det(jacobian)
    if not np.all(determinant > 0):
        raise ValueError("P1 audit requires positively oriented tetrahedra")
    gradients = np.empty((len(tets), 4, 3))
    gradients[:, 1:] = np.linalg.inv(jacobian).transpose(0, 2, 1)
    gradients[:, 0] = -gradients[:, 1:].sum(axis=1)
    epsilon = epsilon_0 * np.asarray(epsilon_r)
    local = np.einsum("nik,njk->nij", gradients, gradients) * (epsilon*determinant/6)[:, None, None]
    rows = np.repeat(tets, 4, axis=1).ravel()
    columns = np.tile(tets, (1, 4)).ravel()
    stiffness = coo_matrix((local.ravel(), (rows, columns)), shape=(len(points_m), len(points_m))).tocsr()
    boundary = np.unique(np.concatenate([ground_nodes, *terminals]))
    if sum(len(np.unique(nodes)) for nodes in [ground_nodes, *terminals]) != len(boundary):
        raise ValueError("Ground/signal terminal node sets overlap")
    voltage = np.zeros((len(points_m), len(terminals)))
    for index, nodes in enumerate(terminals):
        voltage[nodes, index] = 1
    free = np.setdiff1d(np.arange(len(points_m)), boundary)
    if len(free):
        lu = splu(stiffness[free][:, free].tocsc())
        voltage[free] = lu.solve(-stiffness[free][:, boundary] @ voltage[boundary])
    reactions = stiffness @ voltage
    C_energy = voltage.T @ reactions
    C_reaction = np.array([reactions[nodes].sum(axis=0) for nodes in terminals])
    field = -np.einsum("nij,nik->njk", gradients, voltage[tets])  # element, xyz, excitation
    wanted = {tuple(sorted(face)): [] for faces in terminal_faces for face in faces}
    for index, tet in enumerate(tets):
        for selection in ((0,1,2), (0,1,3), (0,2,3), (1,2,3)):
            face = tuple(sorted(tet[list(selection)]))
            if face in wanted:
                wanted[face].append(index)
    C_flux = np.zeros_like(C_energy)
    for index, faces in enumerate(terminal_faces):
        for face in faces:
            coords = points_m[face]
            area_normal = np.cross(coords[1]-coords[0], coords[2]-coords[0])/2
            neighbors = wanted[tuple(sorted(face))]
            if not 1 <= len(neighbors) <= 2:
                raise ValueError("Terminal face has invalid volume adjacency")
            for neighbor in neighbors:
                inward = points[neighbor].mean(axis=0)-coords.mean(axis=0)
                normal = area_normal if np.dot(area_normal, inward) > 0 else -area_normal
                C_flux[index] += epsilon[neighbor] * (normal @ field[neighbor])
    return dict(C_energy_F=C_energy.tolist(), C_reaction_F=C_reaction.tolist(), C_direct_flux_F=C_flux.tolist(),
                energy_reaction_relative=float(np.max(abs(C_energy-C_reaction))/np.max(abs(C_energy))),
                free_residual_C=float(np.max(abs(reactions[free]))) if len(free) else 0,
                total_reaction_charge_C=reactions.sum(axis=0).tolist())


def independent_p1(mesh, config):
    tags, coordinates, element_ids, elements, surfaces, volumes = read_mesh(mesh)
    nodes = np.searchsorted(tags, elements)
    epsilon = np.empty(len(elements))
    element_order = np.argsort(element_ids)
    sorted_ids = element_ids[element_order]
    for material in config["Domains"]["Materials"]:
        for attr in material["Attributes"]:
            positions = element_order[np.searchsorted(sorted_ids, volumes[attr]["elements"])]
            epsilon[positions] = material["Permittivity"]
    def boundary_nodes(attributes):
        return np.unique(np.searchsorted(tags, np.concatenate([surfaces[a]["nodes"].ravel() for a in attributes])))
    ground = boundary_nodes(config["Boundaries"]["Ground"]["Attributes"])
    terminals = [boundary_nodes(item["Attributes"]) for item in config["Boundaries"]["Terminal"]]
    faces = [np.searchsorted(tags, np.concatenate([surfaces[a]["nodes"] for a in item["Attributes"]]))
             for item in config["Boundaries"]["Terminal"]]
    report = solve_p1(coordinates*config["Model"]["L0"], nodes, epsilon, ground, terminals, faces)
    report.update(nodes=len(tags), tetrahedra=len(elements), mesh_sha256=hashlib.sha256(mesh.read_bytes()).hexdigest())
    return report


def read_palace(directory, config, log):
    C = read_table(directory/"terminal-C.csv")
    voltage = read_table(directory/"terminal-V.csv")
    energy = read_table(directory/"domain-E.csv")
    flux = read_table(directory/"surface-F.csv")
    inverse = read_table(directory/"terminal-Cinv.csv")[:, 1:]
    ids = [item["Index"] for item in config["Boundaries"]["Terminal"]]
    for table in (C, voltage, energy, flux):
        if list(table[:, 0].astype(int)) != ids:
            raise ValueError("Palace output terminal ordering differs from config")
    C = C[:, 1:]
    q = (flux[:, 1:]/voltage[:, 1, None]).T
    scale = np.max(abs(C))
    off = C.copy(); np.fill_diagonal(off, 0)
    closures = abs(0.5*np.diag(C)*voltage[:,1]**2-energy[:,1])/energy[:,1]
    iterations = list(map(int,re.findall(r"PCG solver converged in (\d+) iterations",log)))
    return dict(C_F=C.tolist(), C_inverse_per_F=inverse.tolist(), C_charge_F=q.tolist(),
                voltage_V=voltage[:,1].tolist(), energies_J=energy[:,1].tolist(),
                energy_closure_relative=float(closures.max()), symmetry_relative=float(np.max(abs(C-C.T))/scale),
                inverse_consistency_relative=float(np.max(abs(inverse-np.linalg.inv(C)))/np.max(abs(inverse))),
                minimum_eigenvalue_F=float(np.linalg.eigvalsh(C).min()),
                max_positive_offdiagonal_F=float(off.max()), row_sums_F=C.sum(axis=1).tolist(),
                charge_energy_absolute_difference_F=(q-C).tolist(),
                charge_energy_relative_difference=np.divide(q-C,C,out=np.zeros_like(C),where=C!=0).tolist(),
                flux_reciprocity_relative=float(np.max(abs(q-q.T))/scale),
                solver_iterations=iterations, all_terminal_solves_converged=len(iterations)==len(ids),
                H1_unknowns=[int(x) for x in re.findall(r"H1 \(p = \d+\): (\d+)",log)])


def static_model(C, contract, levels, charge_cutoff=18):
    """Conditional dressed-idle sensitivity only; no pulses or reduced error channel."""
    inverse = np.linalg.inv(C)
    ids = contract["geometry"]["terminal_order"]
    charges = np.arange(-charge_cutoff,charge_cutoff+1,dtype=float)
    energies, operators, isolated = [], [], []
    for index, name in enumerate(ids):
        EC = e*e/(2*h)*inverse[index,index]
        EJ = contract["electrical"]["EJmax_over_h"]["value"][name]*1e9
        values, vectors = eigh_tridiagonal(4*EC*charges**2,np.full(2*charge_cutoff,-EJ/2))
        energies.append(values[:levels]-values[0])
        operators.append(vectors[:,:levels].T@(charges[:,None]*vectors[:,:levels]))
        isolated.append(dict(id=name,f01_Hz=float(values[1]-values[0]),alpha_Hz=float(values[2]-2*values[1]+values[0])))
    states = list(itertools.product(range(levels),repeat=4))
    diagonal = np.array([sum(energies[i][state[i]] for i in range(4)) for state in states])
    H = np.diag(diagonal)
    for i in range(4):
        for j in range(i):
            product = np.array([[1.0]])
            for k in range(4):
                product = np.kron(product,operators[k] if k in (i,j) else np.eye(levels))
            H += 4*e*e/h*inverse[i,j]*product
    values,vectors = eigh(H,check_finite=False)
    bits = list(itertools.product(range(2),repeat=4))
    locations = [states.index(bit) for bit in bits]
    rows,columns = linear_sum_assignment(-abs(vectors[locations,:])**2)
    labels={bits[row]:values[col] for row,col in zip(rows,columns)}
    weights=[float(abs(vectors[locations[row],col])**2) for row,col in zip(rows,columns)]
    lambdas={}
    for i in range(4):
        for j in range(i+1,4):
            one_i=tuple(int(k==i) for k in range(4)); one_j=tuple(int(k==j) for k in range(4))
            both=tuple(int(k in (i,j)) for k in range(4))
            lambdas[f"{i}-{j}"]=float((labels[both]-labels[one_i]-labels[one_j]+labels[(0,0,0,0)])/2)
    return dict(retained_levels=levels,minimum_assignment_weight=min(weights),isolated=isolated,
                lambda_over_2pi_Hz=lambdas,
                interpretation="Conditional static model; not scheduled dynamics, a gate fidelity or a Pauli fault probability")


def model_series(C, contract, plan):
    return {str(levels):static_model(C,contract,levels,plan["conditional_static_model"]["charge_cutoff"])
            for levels in plan["conditional_static_model"]["retained_levels"]}


def phase_movement(first, second, plan, levels="5"):
    pairs = [f"{i}-{j}" for i,j in plan["conditional_static_model"]["unintended_pairs"]]
    delta = {pair:abs(first[levels]["lambda_over_2pi_Hz"][pair]-second[levels]["lambda_over_2pi_Hz"][pair]) for pair in pairs}
    maximum=max(delta.values())
    return dict(delta_lambda_over_2pi_Hz=delta,max_Hz=maximum,
                max_phase_rad=2*np.pi*plan["numerical_acceptance"]["declared_window_ns"]*1e-9*maximum)
