	.text
	.amdgcn_target "amdgcn-amd-amdhsa--gfx906:sramecc+"
	.section	.text._ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf,#alloc,#execinstr
	.globl	_ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf ; -- Begin function _ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf
	.p2align	8
	.type	_ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf,@function
_ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf: ; @_ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf
; %bb.0:
	s_load_dwordx2 s[0:1], s[4:5], 0x0
	s_mov_b32 s3, 0
	s_mov_b32 s2, s7
	s_mov_b32 s7, s3
	s_lshl_b64 s[6:7], s[6:7], 3
	v_mov_b32_e32 v2, s7
	v_add_co_u32_e32 v4, vcc, s6, v1
	v_addc_co_u32_e32 v5, vcc, 0, v2, vcc
	s_waitcnt lgkmcnt(0)
	s_ashr_i32 s7, s0, 31
	s_mov_b32 s6, s0
	v_cmp_gt_u64_e32 vcc, s[6:7], v[4:5]
	s_and_saveexec_b64 s[6:7], vcc
	s_cbranch_execz .LBB0_11
; %bb.1:
	s_lshl_b64 s[2:3], s[2:3], 7
	v_lshlrev_b32_e32 v0, 2, v0
	v_mov_b32_e32 v1, s3
	v_add_co_u32_e32 v6, vcc, s2, v0
	v_addc_co_u32_e32 v7, vcc, 0, v1, vcc
	s_ashr_i32 s3, s1, 31
	s_mov_b32 s2, s1
	v_cmp_gt_u64_e32 vcc, s[2:3], v[6:7]
	s_and_b64 exec, exec, vcc
	s_cbranch_execz .LBB0_11
; %bb.2:
	s_load_dwordx2 s[0:1], s[4:5], 0x8
	s_load_dwordx2 s[10:11], s[4:5], 0x10
	s_load_dwordx2 s[8:9], s[4:5], 0x18
	s_load_dwordx2 s[6:7], s[4:5], 0x20
	v_lshlrev_b64 v[0:1], 2, v[4:5]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v2, s1
	v_add_co_u32_e32 v0, vcc, s0, v0
	v_addc_co_u32_e32 v1, vcc, v2, v1, vcc
	global_load_dwordx2 v[8:9], v[0:1], off
	s_load_dwordx2 s[4:5], s[4:5], 0x28
	v_mov_b32_e32 v0, 0
	v_mov_b32_e32 v1, 0
	v_mov_b32_e32 v2, 0
	s_waitcnt vmcnt(0)
	v_sub_u32_e32 v3, v9, v8
	v_cmp_lt_i32_e32 vcc, 3, v3
	v_mov_b32_e32 v3, 0
	s_and_saveexec_b64 s[12:13], vcc
	s_cbranch_execz .LBB0_6
; %bb.3:
	v_ashrrev_i32_e32 v1, 31, v8
	v_mov_b32_e32 v0, v8
	v_lshlrev_b64 v[10:11], 2, v[0:1]
	v_sub_u32_e32 v8, 0, v8
	s_mov_b64 s[14:15], 0
	v_mov_b32_e32 v0, 0
	s_mov_b64 s[16:17], s[8:9]
	s_mov_b64 s[18:19], s[10:11]
	v_mov_b32_e32 v1, 0
	v_mov_b32_e32 v2, 0
	v_mov_b32_e32 v3, 0
.LBB0_4:                                ; =>This Inner Loop Header: Depth=1
	v_mov_b32_e32 v13, s19
	v_add_co_u32_e64 v12, s[0:1], s18, v10
	v_mov_b32_e32 v14, s17
	v_add_co_u32_e32 v28, vcc, s16, v10
	v_addc_co_u32_e64 v13, s[0:1], v13, v11, s[0:1]
	v_addc_co_u32_e32 v29, vcc, v14, v11, vcc
	global_load_dwordx4 v[12:15], v[12:13], off
	v_mov_b32_e32 v32, s7
	s_add_u32 s18, s18, 16
	v_add_u32_e32 v8, -4, v8
	s_addc_u32 s19, s19, 0
	s_add_u32 s16, s16, 16
	s_addc_u32 s17, s17, 0
	s_waitcnt vmcnt(0)
	v_mad_i64_i32 v[16:17], s[0:1], v12, s2, v[6:7]
	v_mad_i64_i32 v[12:13], s[0:1], v13, s2, v[6:7]
	v_lshlrev_b64 v[16:17], 2, v[16:17]
	v_lshlrev_b64 v[12:13], 2, v[12:13]
	v_add_co_u32_e32 v30, vcc, s6, v16
	v_addc_co_u32_e32 v31, vcc, v32, v17, vcc
	v_add_co_u32_e32 v12, vcc, s6, v12
	v_addc_co_u32_e32 v13, vcc, v32, v13, vcc
	global_load_dwordx4 v[16:19], v[28:29], off
	global_load_dwordx4 v[20:23], v[30:31], off
	global_load_dwordx4 v[24:27], v[12:13], off
	v_mad_i64_i32 v[12:13], s[0:1], v14, s2, v[6:7]
	v_mad_i64_i32 v[14:15], s[0:1], v15, s2, v[6:7]
	v_lshlrev_b64 v[12:13], 2, v[12:13]
	v_add_co_u32_e32 v28, vcc, s6, v12
	v_addc_co_u32_e32 v29, vcc, v32, v13, vcc
	v_lshlrev_b64 v[12:13], 2, v[14:15]
	v_add_co_u32_e32 v30, vcc, s6, v12
	v_addc_co_u32_e32 v31, vcc, v32, v13, vcc
	s_waitcnt vmcnt(1)
	v_fmac_f32_e32 v0, v16, v20
	v_fmac_f32_e32 v1, v16, v21
	v_fmac_f32_e32 v2, v16, v22
	v_fmac_f32_e32 v3, v16, v23
	global_load_dwordx4 v[12:15], v[28:29], off
	global_load_dwordx4 v[20:23], v[30:31], off
	s_waitcnt vmcnt(2)
	v_fmac_f32_e32 v0, v17, v24
	v_fmac_f32_e32 v1, v17, v25
	v_fmac_f32_e32 v2, v17, v26
	v_fmac_f32_e32 v3, v17, v27
	v_add_u32_e32 v16, v9, v8
	v_cmp_gt_i32_e32 vcc, 4, v16
	s_or_b64 s[14:15], vcc, s[14:15]
	s_waitcnt vmcnt(1)
	v_fmac_f32_e32 v0, v18, v12
	v_fmac_f32_e32 v1, v18, v13
	v_fmac_f32_e32 v2, v18, v14
	v_fmac_f32_e32 v3, v18, v15
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v0, v19, v20
	v_fmac_f32_e32 v1, v19, v21
	v_fmac_f32_e32 v2, v19, v22
	v_fmac_f32_e32 v3, v19, v23
	s_andn2_b64 exec, exec, s[14:15]
	s_cbranch_execnz .LBB0_4
; %bb.5:
	s_or_b64 exec, exec, s[14:15]
	v_sub_u32_e32 v8, 0, v8
.LBB0_6:
	s_or_b64 exec, exec, s[12:13]
	v_cmp_lt_i32_e32 vcc, v8, v9
	s_and_saveexec_b64 s[0:1], vcc
	s_cbranch_execz .LBB0_10
; %bb.7:
	v_ashrrev_i32_e32 v11, 31, v8
	v_mov_b32_e32 v10, v8
	v_lshlrev_b64 v[12:13], 2, v[10:11]
	v_mov_b32_e32 v11, s11
	v_add_co_u32_e32 v10, vcc, s10, v12
	v_addc_co_u32_e32 v11, vcc, v11, v13, vcc
	v_mov_b32_e32 v14, s9
	v_add_co_u32_e32 v12, vcc, s8, v12
	v_addc_co_u32_e32 v13, vcc, v14, v13, vcc
	s_mov_b64 s[8:9], 0
.LBB0_8:                                ; =>This Inner Loop Header: Depth=1
	global_load_dword v14, v[10:11], off
	global_load_dword v18, v[12:13], off
	v_mov_b32_e32 v16, s7
	v_add_u32_e32 v8, 1, v8
	s_waitcnt vmcnt(1)
	v_mad_i64_i32 v[14:15], s[10:11], v14, s2, v[6:7]
	v_lshlrev_b64 v[14:15], 2, v[14:15]
	v_add_co_u32_e32 v14, vcc, s6, v14
	v_addc_co_u32_e32 v15, vcc, v16, v15, vcc
	global_load_dwordx4 v[14:17], v[14:15], off
	v_add_co_u32_e32 v10, vcc, 4, v10
	v_addc_co_u32_e32 v11, vcc, 0, v11, vcc
	v_add_co_u32_e32 v12, vcc, 4, v12
	v_addc_co_u32_e32 v13, vcc, 0, v13, vcc
	v_cmp_ge_i32_e32 vcc, v8, v9
	s_or_b64 s[8:9], vcc, s[8:9]
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v0, v18, v14
	v_fmac_f32_e32 v1, v18, v15
	v_fmac_f32_e32 v2, v18, v16
	v_fmac_f32_e32 v3, v18, v17
	s_andn2_b64 exec, exec, s[8:9]
	s_cbranch_execnz .LBB0_8
; %bb.9:
	s_or_b64 exec, exec, s[8:9]
.LBB0_10:
	s_or_b64 exec, exec, s[0:1]
	v_mul_lo_u32 v8, v5, s2
	v_mul_lo_u32 v9, v4, s3
	v_mad_u64_u32 v[4:5], s[0:1], v4, s2, 0
	v_add3_u32 v5, v5, v9, v8
	v_lshlrev_b64 v[4:5], 2, v[4:5]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v8, s5
	v_add_co_u32_e32 v9, vcc, s4, v4
	v_addc_co_u32_e32 v8, vcc, v8, v5, vcc
	v_lshlrev_b64 v[4:5], 2, v[6:7]
	v_add_co_u32_e32 v4, vcc, v9, v4
	v_addc_co_u32_e32 v5, vcc, v8, v5, vcc
	global_store_dwordx4 v[4:5], v[0:3], off
.LBB0_11:
	s_endpgm
	.section	.rodata,#alloc
	.p2align	6
	.amdhsa_kernel _ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf
		.amdhsa_group_segment_fixed_size 0
		.amdhsa_private_segment_fixed_size 0
		.amdhsa_kernarg_size 48
		.amdhsa_user_sgpr_count 6
		.amdhsa_user_sgpr_private_segment_buffer 1
		.amdhsa_user_sgpr_dispatch_ptr 0
		.amdhsa_user_sgpr_queue_ptr 0
		.amdhsa_user_sgpr_kernarg_segment_ptr 1
		.amdhsa_user_sgpr_dispatch_id 0
		.amdhsa_user_sgpr_flat_scratch_init 0
		.amdhsa_user_sgpr_private_segment_size 0
		.amdhsa_system_sgpr_private_segment_wavefront_offset 0
		.amdhsa_system_sgpr_workgroup_id_x 1
		.amdhsa_system_sgpr_workgroup_id_y 1
		.amdhsa_system_sgpr_workgroup_id_z 0
		.amdhsa_system_sgpr_workgroup_info 0
		.amdhsa_system_vgpr_workitem_id 1
		.amdhsa_next_free_vgpr 33
		.amdhsa_next_free_sgpr 20
		.amdhsa_reserve_flat_scratch 0
		.amdhsa_reserve_xnack_mask 1
		.amdhsa_float_round_mode_32 0
		.amdhsa_float_round_mode_16_64 0
		.amdhsa_float_denorm_mode_32 3
		.amdhsa_float_denorm_mode_16_64 3
		.amdhsa_dx10_clamp 1
		.amdhsa_ieee_mode 1
		.amdhsa_fp16_overflow 0
		.amdhsa_exception_fp_ieee_invalid_op 0
		.amdhsa_exception_fp_denorm_src 0
		.amdhsa_exception_fp_ieee_div_zero 0
		.amdhsa_exception_fp_ieee_overflow 0
		.amdhsa_exception_fp_ieee_underflow 0
		.amdhsa_exception_fp_ieee_inexact 0
		.amdhsa_exception_int_div_zero 0
	.end_amdhsa_kernel
	.section	.text._ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf,#alloc,#execinstr
.Lfunc_end0:
	.size	_ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf, .Lfunc_end0-_ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf
                                        ; -- End function
	.section	.AMDGPU.csdata
; Kernel info:
; codeLenInByte = 864
; NumSgprs: 22
; NumVgprs: 33
; ScratchSize: 0
; MemoryBound: 0
; FloatMode: 240
; IeeeMode: 1
; LDSByteSize: 0 bytes/workgroup (compile time only)
; SGPRBlocks: 2
; VGPRBlocks: 8
; NumSGPRsForWavesPerEU: 22
; NumVGPRsForWavesPerEU: 33
; Occupancy: 7
; WaveLimiterHint : 1
; COMPUTE_PGM_RSRC2:SCRATCH_EN: 0
; COMPUTE_PGM_RSRC2:USER_SGPR: 6
; COMPUTE_PGM_RSRC2:TRAP_HANDLER: 0
; COMPUTE_PGM_RSRC2:TGID_X_EN: 1
; COMPUTE_PGM_RSRC2:TGID_Y_EN: 1
; COMPUTE_PGM_RSRC2:TGID_Z_EN: 0
; COMPUTE_PGM_RSRC2:TIDIG_COMP_CNT: 1
	.section	.text._ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf,#alloc,#execinstr
	.globl	_ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf ; -- Begin function _ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf
	.p2align	8
	.type	_ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf,@function
_ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf: ; @_ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf
; %bb.0:
	s_load_dwordx2 s[0:1], s[4:5], 0x0
	s_mov_b32 s3, 0
	s_mov_b32 s2, s7
	s_mov_b32 s7, s3
	s_lshl_b64 s[6:7], s[6:7], 3
	v_mov_b32_e32 v3, s7
	v_add_co_u32_e32 v2, vcc, s6, v1
	v_addc_co_u32_e32 v3, vcc, 0, v3, vcc
	s_waitcnt lgkmcnt(0)
	s_ashr_i32 s7, s0, 31
	s_mov_b32 s6, s0
	v_cmp_gt_u64_e32 vcc, s[6:7], v[2:3]
	s_and_saveexec_b64 s[6:7], vcc
	s_cbranch_execz .LBB1_59
; %bb.1:
	s_load_dwordx2 s[6:7], s[4:5], 0x8
	s_load_dwordx2 s[22:23], s[4:5], 0x10
	s_load_dwordx2 s[20:21], s[4:5], 0x18
	s_load_dwordx2 s[18:19], s[4:5], 0x20
	v_lshlrev_b64 v[4:5], 2, v[2:3]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v1, s7
	v_add_co_u32_e32 v4, vcc, s6, v4
	v_addc_co_u32_e32 v5, vcc, v1, v5, vcc
	global_load_dwordx2 v[4:5], v[4:5], off
	s_lshl_b64 s[2:3], s[2:3], 8
	v_or_b32_e32 v0, s2, v0
	v_mov_b32_e32 v1, s3
                                        ; implicit-def: $sgpr2_sgpr3
	s_waitcnt vmcnt(0)
	v_sub_u32_e32 v6, v5, v4
	v_cmp_gt_i32_e32 vcc, 2, v6
	s_and_saveexec_b64 s[6:7], vcc
	s_xor_b64 s[6:7], exec, s[6:7]
; %bb.2:
	s_ashr_i32 s3, s1, 31
	s_mov_b32 s2, s1
; %bb.3:
	s_or_saveexec_b64 s[24:25], s[6:7]
	s_load_dwordx2 s[16:17], s[4:5], 0x28
	v_mov_b32_e32 v7, s3
	v_mov_b32_e32 v16, 0
	v_mov_b32_e32 v6, s2
	v_mov_b32_e32 v17, 0
	v_mov_b32_e32 v18, 0
	v_mov_b32_e32 v19, 0
	v_mov_b32_e32 v20, 0
	v_mov_b32_e32 v21, 0
	v_mov_b32_e32 v22, 0
	v_mov_b32_e32 v23, 0
	s_xor_b64 exec, exec, s[24:25]
	s_cbranch_execz .LBB1_23
; %bb.4:
	v_add_co_u32_e32 v6, vcc, 32, v0
	s_ashr_i32 s27, s1, 31
	s_mov_b32 s26, s1
	v_addc_co_u32_e32 v7, vcc, 0, v1, vcc
	v_cmp_gt_u64_e64 s[2:3], s[26:27], v[6:7]
	v_add_co_u32_e32 v6, vcc, 64, v0
	v_addc_co_u32_e32 v7, vcc, 0, v1, vcc
	s_movk_i32 s6, 0x60
	v_cmp_gt_u64_e64 s[4:5], s[26:27], v[6:7]
	v_add_co_u32_e32 v6, vcc, s6, v0
	v_addc_co_u32_e32 v7, vcc, 0, v1, vcc
	s_movk_i32 s8, 0x80
	v_cmp_gt_u64_e64 s[6:7], s[26:27], v[6:7]
	v_add_co_u32_e32 v6, vcc, s8, v0
	v_addc_co_u32_e32 v7, vcc, 0, v1, vcc
	s_movk_i32 s10, 0xa0
	v_cmp_gt_u64_e64 s[8:9], s[26:27], v[6:7]
	v_add_co_u32_e32 v6, vcc, s10, v0
	v_addc_co_u32_e32 v7, vcc, 0, v1, vcc
	s_movk_i32 s12, 0xc0
	v_cmp_gt_u64_e64 s[10:11], s[26:27], v[6:7]
	v_add_co_u32_e32 v6, vcc, s12, v0
	v_addc_co_u32_e32 v7, vcc, 0, v1, vcc
	s_movk_i32 s14, 0xe0
	v_cmp_gt_u64_e64 s[12:13], s[26:27], v[6:7]
	v_add_co_u32_e32 v6, vcc, s14, v0
	v_addc_co_u32_e32 v7, vcc, 0, v1, vcc
	v_cmp_gt_u64_e32 vcc, s[26:27], v[6:7]
	v_ashrrev_i32_e32 v7, 31, v4
	v_mov_b32_e32 v6, v4
	v_lshlrev_b64 v[6:7], 2, v[6:7]
	v_cmp_gt_u64_e64 s[0:1], s[26:27], v[0:1]
	v_add_co_u32_e64 v8, s[14:15], 4, v6
	v_addc_co_u32_e64 v9, s[14:15], 0, v7, s[14:15]
	v_mov_b32_e32 v7, s23
	v_add_co_u32_e64 v6, s[14:15], s22, v8
	v_addc_co_u32_e64 v7, s[14:15], v7, v9, s[14:15]
	v_mov_b32_e32 v10, s21
	v_add_co_u32_e64 v8, s[14:15], s20, v8
	v_sub_u32_e32 v4, 0, v4
	v_addc_co_u32_e64 v9, s[14:15], v10, v9, s[14:15]
	s_mov_b64 s[28:29], 0
	v_mov_b32_e32 v23, 0
	v_mov_b32_e32 v22, 0
	v_mov_b32_e32 v21, 0
	v_mov_b32_e32 v20, 0
	v_mov_b32_e32 v19, 0
	v_mov_b32_e32 v18, 0
	v_mov_b32_e32 v17, 0
	v_mov_b32_e32 v16, 0
	s_branch .LBB1_6
.LBB1_5:                                ;   in Loop: Header=BB1_6 Depth=1
	s_or_b64 exec, exec, s[30:31]
	s_waitcnt vmcnt(0)
	v_fma_f32 v12, v10, v24, v23
	v_fmac_f32_e32 v12, v11, v25
	v_cndmask_b32_e64 v23, v23, v12, s[0:1]
	v_fma_f32 v12, v10, v26, v22
	v_fmac_f32_e32 v12, v11, v27
	v_cndmask_b32_e64 v22, v22, v12, s[2:3]
	v_fma_f32 v12, v10, v28, v21
	v_fmac_f32_e32 v12, v11, v29
	v_cndmask_b32_e64 v21, v21, v12, s[4:5]
	v_fma_f32 v12, v10, v30, v20
	v_fmac_f32_e32 v12, v11, v31
	v_cndmask_b32_e64 v20, v20, v12, s[6:7]
	v_fma_f32 v12, v10, v32, v19
	v_fmac_f32_e32 v12, v11, v33
	v_cndmask_b32_e64 v19, v19, v12, s[8:9]
	v_fma_f32 v12, v10, v34, v18
	v_fmac_f32_e32 v12, v11, v35
	v_cndmask_b32_e64 v18, v18, v12, s[10:11]
	v_fma_f32 v12, v10, v36, v17
	v_fma_f32 v10, v10, v38, v16
	v_fmac_f32_e32 v10, v11, v39
	v_add_co_u32_e64 v6, s[14:15], 8, v6
	v_add_u32_e32 v4, -2, v4
	v_cndmask_b32_e32 v16, v16, v10, vcc
	v_addc_co_u32_e64 v7, s[14:15], 0, v7, s[14:15]
	v_add_u32_e32 v10, v5, v4
	v_cmp_gt_i32_e64 s[14:15], 2, v10
	v_fmac_f32_e32 v12, v11, v37
	s_or_b64 s[28:29], s[14:15], s[28:29]
	v_add_co_u32_e64 v8, s[14:15], 8, v8
	v_cndmask_b32_e64 v17, v17, v12, s[12:13]
	v_addc_co_u32_e64 v9, s[14:15], 0, v9, s[14:15]
	s_andn2_b64 exec, exec, s[28:29]
	s_cbranch_execz .LBB1_22
.LBB1_6:                                ; =>This Inner Loop Header: Depth=1
	global_load_dwordx2 v[12:13], v[6:7], off offset:-4
	global_load_dwordx2 v[10:11], v[8:9], off offset:-4
	v_mov_b32_e32 v24, 0
	v_mov_b32_e32 v25, 0
	s_waitcnt vmcnt(1)
	v_mad_i64_i32 v[14:15], s[14:15], v12, s26, 0
	v_mad_i64_i32 v[12:13], s[14:15], v13, s26, 0
	s_and_saveexec_b64 s[30:31], s[0:1]
	s_cbranch_execz .LBB1_8
; %bb.7:                                ;   in Loop: Header=BB1_6 Depth=1
	v_add_co_u32_e64 v24, s[14:15], v0, v14
	v_addc_co_u32_e64 v25, s[14:15], v1, v15, s[14:15]
	v_lshlrev_b64 v[24:25], 2, v[24:25]
	v_mov_b32_e32 v29, s19
	v_add_co_u32_e64 v26, s[14:15], s18, v24
	v_addc_co_u32_e64 v27, s[14:15], v29, v25, s[14:15]
	v_add_co_u32_e64 v24, s[14:15], v0, v12
	v_addc_co_u32_e64 v25, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[24:25], 2, v[24:25]
	v_add_co_u32_e64 v28, s[14:15], s18, v24
	v_addc_co_u32_e64 v29, s[14:15], v29, v25, s[14:15]
	global_load_dword v24, v[26:27], off
	global_load_dword v25, v[28:29], off
.LBB1_8:                                ;   in Loop: Header=BB1_6 Depth=1
	s_or_b64 exec, exec, s[30:31]
	v_mov_b32_e32 v26, 0
	v_mov_b32_e32 v27, 0
	s_and_saveexec_b64 s[30:31], s[2:3]
	s_cbranch_execz .LBB1_10
; %bb.9:                                ;   in Loop: Header=BB1_6 Depth=1
	v_add_co_u32_e64 v26, s[14:15], v0, v14
	v_addc_co_u32_e64 v27, s[14:15], v1, v15, s[14:15]
	v_lshlrev_b64 v[26:27], 2, v[26:27]
	v_mov_b32_e32 v31, s19
	v_add_co_u32_e64 v28, s[14:15], s18, v26
	v_addc_co_u32_e64 v29, s[14:15], v31, v27, s[14:15]
	v_add_co_u32_e64 v26, s[14:15], v0, v12
	v_addc_co_u32_e64 v27, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[26:27], 2, v[26:27]
	v_add_co_u32_e64 v30, s[14:15], s18, v26
	v_addc_co_u32_e64 v31, s[14:15], v31, v27, s[14:15]
	global_load_dword v26, v[28:29], off offset:128
	global_load_dword v27, v[30:31], off offset:128
.LBB1_10:                               ;   in Loop: Header=BB1_6 Depth=1
	s_or_b64 exec, exec, s[30:31]
	v_mov_b32_e32 v28, 0
	v_mov_b32_e32 v29, 0
	s_and_saveexec_b64 s[30:31], s[4:5]
	s_cbranch_execz .LBB1_12
; %bb.11:                               ;   in Loop: Header=BB1_6 Depth=1
	v_add_co_u32_e64 v28, s[14:15], v0, v14
	v_addc_co_u32_e64 v29, s[14:15], v1, v15, s[14:15]
	v_lshlrev_b64 v[28:29], 2, v[28:29]
	v_mov_b32_e32 v33, s19
	v_add_co_u32_e64 v30, s[14:15], s18, v28
	v_addc_co_u32_e64 v31, s[14:15], v33, v29, s[14:15]
	v_add_co_u32_e64 v28, s[14:15], v0, v12
	v_addc_co_u32_e64 v29, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[28:29], 2, v[28:29]
	v_add_co_u32_e64 v32, s[14:15], s18, v28
	v_addc_co_u32_e64 v33, s[14:15], v33, v29, s[14:15]
	global_load_dword v28, v[30:31], off offset:256
	global_load_dword v29, v[32:33], off offset:256
.LBB1_12:                               ;   in Loop: Header=BB1_6 Depth=1
	s_or_b64 exec, exec, s[30:31]
	v_mov_b32_e32 v30, 0
	v_mov_b32_e32 v31, 0
	s_and_saveexec_b64 s[30:31], s[6:7]
	s_cbranch_execz .LBB1_14
; %bb.13:                               ;   in Loop: Header=BB1_6 Depth=1
	v_add_co_u32_e64 v30, s[14:15], v0, v14
	v_addc_co_u32_e64 v31, s[14:15], v1, v15, s[14:15]
	v_lshlrev_b64 v[30:31], 2, v[30:31]
	v_mov_b32_e32 v35, s19
	v_add_co_u32_e64 v32, s[14:15], s18, v30
	v_addc_co_u32_e64 v33, s[14:15], v35, v31, s[14:15]
	v_add_co_u32_e64 v30, s[14:15], v0, v12
	v_addc_co_u32_e64 v31, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[30:31], 2, v[30:31]
	v_add_co_u32_e64 v34, s[14:15], s18, v30
	v_addc_co_u32_e64 v35, s[14:15], v35, v31, s[14:15]
	global_load_dword v30, v[32:33], off offset:384
	global_load_dword v31, v[34:35], off offset:384
.LBB1_14:                               ;   in Loop: Header=BB1_6 Depth=1
	s_or_b64 exec, exec, s[30:31]
	v_mov_b32_e32 v32, 0
	v_mov_b32_e32 v33, 0
	s_and_saveexec_b64 s[30:31], s[8:9]
	s_cbranch_execz .LBB1_16
; %bb.15:                               ;   in Loop: Header=BB1_6 Depth=1
	v_add_co_u32_e64 v32, s[14:15], v0, v14
	v_addc_co_u32_e64 v33, s[14:15], v1, v15, s[14:15]
	v_lshlrev_b64 v[32:33], 2, v[32:33]
	v_mov_b32_e32 v37, s19
	v_add_co_u32_e64 v34, s[14:15], s18, v32
	v_addc_co_u32_e64 v35, s[14:15], v37, v33, s[14:15]
	v_add_co_u32_e64 v32, s[14:15], v0, v12
	v_addc_co_u32_e64 v33, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[32:33], 2, v[32:33]
	v_add_co_u32_e64 v36, s[14:15], s18, v32
	v_addc_co_u32_e64 v37, s[14:15], v37, v33, s[14:15]
	global_load_dword v32, v[34:35], off offset:512
	global_load_dword v33, v[36:37], off offset:512
.LBB1_16:                               ;   in Loop: Header=BB1_6 Depth=1
	s_or_b64 exec, exec, s[30:31]
	v_mov_b32_e32 v34, 0
	v_mov_b32_e32 v35, 0
	s_and_saveexec_b64 s[30:31], s[10:11]
	s_cbranch_execz .LBB1_18
; %bb.17:                               ;   in Loop: Header=BB1_6 Depth=1
	v_add_co_u32_e64 v34, s[14:15], v0, v14
	v_addc_co_u32_e64 v35, s[14:15], v1, v15, s[14:15]
	v_lshlrev_b64 v[34:35], 2, v[34:35]
	v_mov_b32_e32 v39, s19
	v_add_co_u32_e64 v36, s[14:15], s18, v34
	v_addc_co_u32_e64 v37, s[14:15], v39, v35, s[14:15]
	v_add_co_u32_e64 v34, s[14:15], v0, v12
	v_addc_co_u32_e64 v35, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[34:35], 2, v[34:35]
	v_add_co_u32_e64 v38, s[14:15], s18, v34
	v_addc_co_u32_e64 v39, s[14:15], v39, v35, s[14:15]
	global_load_dword v34, v[36:37], off offset:640
	global_load_dword v35, v[38:39], off offset:640
.LBB1_18:                               ;   in Loop: Header=BB1_6 Depth=1
	s_or_b64 exec, exec, s[30:31]
	v_mov_b32_e32 v36, 0
	v_mov_b32_e32 v37, 0
	s_and_saveexec_b64 s[30:31], s[12:13]
	s_cbranch_execz .LBB1_20
; %bb.19:                               ;   in Loop: Header=BB1_6 Depth=1
	v_add_co_u32_e64 v36, s[14:15], v0, v14
	v_addc_co_u32_e64 v37, s[14:15], v1, v15, s[14:15]
	v_lshlrev_b64 v[36:37], 2, v[36:37]
	v_mov_b32_e32 v41, s19
	v_add_co_u32_e64 v38, s[14:15], s18, v36
	v_addc_co_u32_e64 v39, s[14:15], v41, v37, s[14:15]
	v_add_co_u32_e64 v36, s[14:15], v0, v12
	v_addc_co_u32_e64 v37, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[36:37], 2, v[36:37]
	v_add_co_u32_e64 v40, s[14:15], s18, v36
	v_addc_co_u32_e64 v41, s[14:15], v41, v37, s[14:15]
	global_load_dword v36, v[38:39], off offset:768
	global_load_dword v37, v[40:41], off offset:768
.LBB1_20:                               ;   in Loop: Header=BB1_6 Depth=1
	s_or_b64 exec, exec, s[30:31]
	v_mov_b32_e32 v38, 0
	v_mov_b32_e32 v39, 0
	s_and_saveexec_b64 s[30:31], vcc
	s_cbranch_execz .LBB1_5
; %bb.21:                               ;   in Loop: Header=BB1_6 Depth=1
	v_add_co_u32_e64 v14, s[14:15], v0, v14
	v_addc_co_u32_e64 v15, s[14:15], v1, v15, s[14:15]
	v_lshlrev_b64 v[14:15], 2, v[14:15]
	v_mov_b32_e32 v38, s19
	v_add_co_u32_e64 v14, s[14:15], s18, v14
	v_addc_co_u32_e64 v15, s[14:15], v38, v15, s[14:15]
	v_add_co_u32_e64 v12, s[14:15], v0, v12
	v_addc_co_u32_e64 v13, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[12:13], 2, v[12:13]
	v_add_co_u32_e64 v12, s[14:15], s18, v12
	v_addc_co_u32_e64 v13, s[14:15], v38, v13, s[14:15]
	global_load_dword v38, v[14:15], off offset:896
	global_load_dword v39, v[12:13], off offset:896
	s_branch .LBB1_5
.LBB1_22:
	s_or_b64 exec, exec, s[28:29]
	v_mov_b32_e32 v6, s26
	v_sub_u32_e32 v4, 0, v4
	v_mov_b32_e32 v7, s27
.LBB1_23:
	s_or_b64 exec, exec, s[24:25]
	v_cmp_lt_i32_e32 vcc, v4, v5
	s_and_saveexec_b64 s[24:25], vcc
	s_cbranch_execz .LBB1_43
; %bb.24:
	v_add_co_u32_e32 v8, vcc, 32, v0
	v_addc_co_u32_e32 v9, vcc, 0, v1, vcc
	v_cmp_lt_u64_e64 s[2:3], v[8:9], v[6:7]
	v_add_co_u32_e32 v8, vcc, 64, v0
	v_addc_co_u32_e32 v9, vcc, 0, v1, vcc
	v_cmp_lt_u64_e64 s[4:5], v[8:9], v[6:7]
	v_add_co_u32_e32 v8, vcc, 0x60, v0
	v_addc_co_u32_e32 v9, vcc, 0, v1, vcc
	v_cmp_lt_u64_e64 s[6:7], v[8:9], v[6:7]
	v_add_co_u32_e32 v8, vcc, 0x80, v0
	v_addc_co_u32_e32 v9, vcc, 0, v1, vcc
	v_cmp_lt_u64_e64 s[8:9], v[8:9], v[6:7]
	v_add_co_u32_e32 v8, vcc, 0xa0, v0
	v_addc_co_u32_e32 v9, vcc, 0, v1, vcc
	v_cmp_lt_u64_e64 s[10:11], v[8:9], v[6:7]
	v_add_co_u32_e32 v8, vcc, 0xc0, v0
	v_addc_co_u32_e32 v9, vcc, 0, v1, vcc
	v_cmp_lt_u64_e64 s[12:13], v[8:9], v[6:7]
	v_add_co_u32_e32 v8, vcc, 0xe0, v0
	v_addc_co_u32_e32 v9, vcc, 0, v1, vcc
	v_cmp_lt_u64_e32 vcc, v[8:9], v[6:7]
	v_ashrrev_i32_e32 v9, 31, v4
	v_mov_b32_e32 v8, v4
	v_lshlrev_b64 v[10:11], 2, v[8:9]
	v_mov_b32_e32 v9, s23
	v_add_co_u32_e64 v8, s[14:15], s22, v10
	v_addc_co_u32_e64 v9, s[14:15], v9, v11, s[14:15]
	v_cmp_lt_u64_e64 s[0:1], v[0:1], v[6:7]
	v_mov_b32_e32 v12, s21
	v_add_co_u32_e64 v10, s[14:15], s20, v10
	v_addc_co_u32_e64 v11, s[14:15], v12, v11, s[14:15]
	s_mov_b64 s[20:21], 0
	s_branch .LBB1_26
.LBB1_25:                               ;   in Loop: Header=BB1_26 Depth=1
	s_or_b64 exec, exec, s[22:23]
	v_add_co_u32_e64 v8, s[14:15], 4, v8
	v_add_u32_e32 v4, 1, v4
	v_addc_co_u32_e64 v9, s[14:15], 0, v9, s[14:15]
	v_cmp_ge_i32_e64 s[14:15], v4, v5
	s_or_b64 s[20:21], s[14:15], s[20:21]
	v_add_co_u32_e64 v10, s[14:15], 4, v10
	v_addc_co_u32_e64 v11, s[14:15], 0, v11, s[14:15]
	s_andn2_b64 exec, exec, s[20:21]
	s_cbranch_execz .LBB1_42
.LBB1_26:                               ; =>This Inner Loop Header: Depth=1
	global_load_dword v12, v[8:9], off
	s_waitcnt vmcnt(1)
	global_load_dword v14, v[10:11], off
	s_waitcnt vmcnt(1)
	v_ashrrev_i32_e32 v13, 31, v12
	v_mul_lo_u32 v15, v12, v7
	v_mul_lo_u32 v24, v13, v6
	v_mad_u64_u32 v[12:13], s[14:15], v12, v6, 0
	v_add3_u32 v13, v13, v15, v24
	s_and_saveexec_b64 s[22:23], s[0:1]
	s_cbranch_execnz .LBB1_34
; %bb.27:                               ;   in Loop: Header=BB1_26 Depth=1
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[2:3]
	s_cbranch_execnz .LBB1_35
.LBB1_28:                               ;   in Loop: Header=BB1_26 Depth=1
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[4:5]
	s_cbranch_execnz .LBB1_36
.LBB1_29:                               ;   in Loop: Header=BB1_26 Depth=1
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[6:7]
	s_cbranch_execnz .LBB1_37
.LBB1_30:                               ;   in Loop: Header=BB1_26 Depth=1
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[8:9]
	s_cbranch_execnz .LBB1_38
.LBB1_31:                               ;   in Loop: Header=BB1_26 Depth=1
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[10:11]
	s_cbranch_execnz .LBB1_39
.LBB1_32:                               ;   in Loop: Header=BB1_26 Depth=1
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[12:13]
	s_cbranch_execnz .LBB1_40
.LBB1_33:                               ;   in Loop: Header=BB1_26 Depth=1
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], vcc
	s_cbranch_execz .LBB1_25
	s_branch .LBB1_41
.LBB1_34:                               ;   in Loop: Header=BB1_26 Depth=1
	v_add_co_u32_e64 v24, s[14:15], v0, v12
	v_addc_co_u32_e64 v25, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[24:25], 2, v[24:25]
	v_mov_b32_e32 v15, s19
	v_add_co_u32_e64 v24, s[14:15], s18, v24
	v_addc_co_u32_e64 v25, s[14:15], v15, v25, s[14:15]
	global_load_dword v15, v[24:25], off
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v23, v14, v15
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[2:3]
	s_cbranch_execz .LBB1_28
.LBB1_35:                               ;   in Loop: Header=BB1_26 Depth=1
	v_add_co_u32_e64 v24, s[14:15], v0, v12
	v_addc_co_u32_e64 v25, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[24:25], 2, v[24:25]
	v_mov_b32_e32 v15, s19
	v_add_co_u32_e64 v24, s[14:15], s18, v24
	v_addc_co_u32_e64 v25, s[14:15], v15, v25, s[14:15]
	global_load_dword v15, v[24:25], off offset:128
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v22, v14, v15
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[4:5]
	s_cbranch_execz .LBB1_29
.LBB1_36:                               ;   in Loop: Header=BB1_26 Depth=1
	v_add_co_u32_e64 v24, s[14:15], v0, v12
	v_addc_co_u32_e64 v25, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[24:25], 2, v[24:25]
	v_mov_b32_e32 v15, s19
	v_add_co_u32_e64 v24, s[14:15], s18, v24
	v_addc_co_u32_e64 v25, s[14:15], v15, v25, s[14:15]
	global_load_dword v15, v[24:25], off offset:256
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v21, v14, v15
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[6:7]
	s_cbranch_execz .LBB1_30
.LBB1_37:                               ;   in Loop: Header=BB1_26 Depth=1
	v_add_co_u32_e64 v24, s[14:15], v0, v12
	v_addc_co_u32_e64 v25, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[24:25], 2, v[24:25]
	v_mov_b32_e32 v15, s19
	v_add_co_u32_e64 v24, s[14:15], s18, v24
	v_addc_co_u32_e64 v25, s[14:15], v15, v25, s[14:15]
	global_load_dword v15, v[24:25], off offset:384
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v20, v14, v15
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[8:9]
	s_cbranch_execz .LBB1_31
.LBB1_38:                               ;   in Loop: Header=BB1_26 Depth=1
	v_add_co_u32_e64 v24, s[14:15], v0, v12
	v_addc_co_u32_e64 v25, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[24:25], 2, v[24:25]
	v_mov_b32_e32 v15, s19
	v_add_co_u32_e64 v24, s[14:15], s18, v24
	v_addc_co_u32_e64 v25, s[14:15], v15, v25, s[14:15]
	global_load_dword v15, v[24:25], off offset:512
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v19, v14, v15
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[10:11]
	s_cbranch_execz .LBB1_32
.LBB1_39:                               ;   in Loop: Header=BB1_26 Depth=1
	v_add_co_u32_e64 v24, s[14:15], v0, v12
	v_addc_co_u32_e64 v25, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[24:25], 2, v[24:25]
	v_mov_b32_e32 v15, s19
	v_add_co_u32_e64 v24, s[14:15], s18, v24
	v_addc_co_u32_e64 v25, s[14:15], v15, v25, s[14:15]
	global_load_dword v15, v[24:25], off offset:640
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v18, v14, v15
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], s[12:13]
	s_cbranch_execz .LBB1_33
.LBB1_40:                               ;   in Loop: Header=BB1_26 Depth=1
	v_add_co_u32_e64 v24, s[14:15], v0, v12
	v_addc_co_u32_e64 v25, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[24:25], 2, v[24:25]
	v_mov_b32_e32 v15, s19
	v_add_co_u32_e64 v24, s[14:15], s18, v24
	v_addc_co_u32_e64 v25, s[14:15], v15, v25, s[14:15]
	global_load_dword v15, v[24:25], off offset:768
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v17, v14, v15
	s_or_b64 exec, exec, s[22:23]
	s_and_saveexec_b64 s[22:23], vcc
	s_cbranch_execz .LBB1_25
.LBB1_41:                               ;   in Loop: Header=BB1_26 Depth=1
	v_add_co_u32_e64 v12, s[14:15], v0, v12
	v_addc_co_u32_e64 v13, s[14:15], v1, v13, s[14:15]
	v_lshlrev_b64 v[12:13], 2, v[12:13]
	v_mov_b32_e32 v15, s19
	v_add_co_u32_e64 v12, s[14:15], s18, v12
	v_addc_co_u32_e64 v13, s[14:15], v15, v13, s[14:15]
	global_load_dword v12, v[12:13], off offset:896
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v16, v14, v12
	s_branch .LBB1_25
.LBB1_42:
	s_or_b64 exec, exec, s[20:21]
.LBB1_43:
	s_or_b64 exec, exec, s[24:25]
	v_mul_lo_u32 v4, v3, v6
	v_mul_lo_u32 v5, v2, v7
	v_mad_u64_u32 v[2:3], s[0:1], v2, v6, 0
	v_cmp_lt_u64_e32 vcc, v[0:1], v[6:7]
	v_add3_u32 v3, v3, v5, v4
	s_and_saveexec_b64 s[0:1], vcc
	s_cbranch_execz .LBB1_45
; %bb.44:
	v_add_co_u32_e32 v4, vcc, v0, v2
	v_addc_co_u32_e32 v5, vcc, v1, v3, vcc
	v_lshlrev_b64 v[4:5], 2, v[4:5]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v8, s17
	v_add_co_u32_e32 v4, vcc, s16, v4
	v_addc_co_u32_e32 v5, vcc, v8, v5, vcc
	global_store_dword v[4:5], v23, off
.LBB1_45:
	s_or_b64 exec, exec, s[0:1]
	v_add_co_u32_e32 v4, vcc, 32, v0
	v_addc_co_u32_e32 v5, vcc, 0, v1, vcc
	v_cmp_lt_u64_e32 vcc, v[4:5], v[6:7]
	s_and_saveexec_b64 s[0:1], vcc
	s_cbranch_execz .LBB1_47
; %bb.46:
	v_add_co_u32_e32 v4, vcc, v0, v2
	v_addc_co_u32_e32 v5, vcc, v1, v3, vcc
	v_lshlrev_b64 v[4:5], 2, v[4:5]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v8, s17
	v_add_co_u32_e32 v4, vcc, s16, v4
	v_addc_co_u32_e32 v5, vcc, v8, v5, vcc
	global_store_dword v[4:5], v22, off offset:128
.LBB1_47:
	s_or_b64 exec, exec, s[0:1]
	v_add_co_u32_e32 v4, vcc, 64, v0
	v_addc_co_u32_e32 v5, vcc, 0, v1, vcc
	v_cmp_lt_u64_e32 vcc, v[4:5], v[6:7]
	s_and_saveexec_b64 s[0:1], vcc
	s_cbranch_execz .LBB1_49
; %bb.48:
	v_add_co_u32_e32 v4, vcc, v0, v2
	v_addc_co_u32_e32 v5, vcc, v1, v3, vcc
	v_lshlrev_b64 v[4:5], 2, v[4:5]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v8, s17
	v_add_co_u32_e32 v4, vcc, s16, v4
	v_addc_co_u32_e32 v5, vcc, v8, v5, vcc
	global_store_dword v[4:5], v21, off offset:256
.LBB1_49:
	s_or_b64 exec, exec, s[0:1]
	v_add_co_u32_e32 v4, vcc, 0x60, v0
	v_addc_co_u32_e32 v5, vcc, 0, v1, vcc
	v_cmp_lt_u64_e32 vcc, v[4:5], v[6:7]
	s_and_saveexec_b64 s[0:1], vcc
	s_cbranch_execz .LBB1_51
; %bb.50:
	v_add_co_u32_e32 v4, vcc, v0, v2
	v_addc_co_u32_e32 v5, vcc, v1, v3, vcc
	v_lshlrev_b64 v[4:5], 2, v[4:5]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v8, s17
	v_add_co_u32_e32 v4, vcc, s16, v4
	v_addc_co_u32_e32 v5, vcc, v8, v5, vcc
	global_store_dword v[4:5], v20, off offset:384
.LBB1_51:
	s_or_b64 exec, exec, s[0:1]
	v_add_co_u32_e32 v4, vcc, 0x80, v0
	v_addc_co_u32_e32 v5, vcc, 0, v1, vcc
	v_cmp_lt_u64_e32 vcc, v[4:5], v[6:7]
	s_and_saveexec_b64 s[0:1], vcc
	s_cbranch_execz .LBB1_53
; %bb.52:
	v_add_co_u32_e32 v4, vcc, v0, v2
	v_addc_co_u32_e32 v5, vcc, v1, v3, vcc
	v_lshlrev_b64 v[4:5], 2, v[4:5]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v8, s17
	v_add_co_u32_e32 v4, vcc, s16, v4
	v_addc_co_u32_e32 v5, vcc, v8, v5, vcc
	global_store_dword v[4:5], v19, off offset:512
.LBB1_53:
	s_or_b64 exec, exec, s[0:1]
	v_add_co_u32_e32 v4, vcc, 0xa0, v0
	v_addc_co_u32_e32 v5, vcc, 0, v1, vcc
	v_cmp_lt_u64_e32 vcc, v[4:5], v[6:7]
	s_and_saveexec_b64 s[0:1], vcc
	s_cbranch_execz .LBB1_55
; %bb.54:
	v_add_co_u32_e32 v4, vcc, v0, v2
	v_addc_co_u32_e32 v5, vcc, v1, v3, vcc
	v_lshlrev_b64 v[4:5], 2, v[4:5]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v8, s17
	v_add_co_u32_e32 v4, vcc, s16, v4
	v_addc_co_u32_e32 v5, vcc, v8, v5, vcc
	global_store_dword v[4:5], v18, off offset:640
.LBB1_55:
	s_or_b64 exec, exec, s[0:1]
	v_add_co_u32_e32 v4, vcc, 0xc0, v0
	v_addc_co_u32_e32 v5, vcc, 0, v1, vcc
	v_cmp_lt_u64_e32 vcc, v[4:5], v[6:7]
	s_and_saveexec_b64 s[0:1], vcc
	s_cbranch_execz .LBB1_57
; %bb.56:
	v_add_co_u32_e32 v4, vcc, v0, v2
	v_addc_co_u32_e32 v5, vcc, v1, v3, vcc
	v_lshlrev_b64 v[4:5], 2, v[4:5]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v8, s17
	v_add_co_u32_e32 v4, vcc, s16, v4
	v_addc_co_u32_e32 v5, vcc, v8, v5, vcc
	global_store_dword v[4:5], v17, off offset:768
.LBB1_57:
	s_or_b64 exec, exec, s[0:1]
	v_add_co_u32_e32 v4, vcc, 0xe0, v0
	v_addc_co_u32_e32 v5, vcc, 0, v1, vcc
	v_cmp_lt_u64_e32 vcc, v[4:5], v[6:7]
	s_and_b64 exec, exec, vcc
	s_cbranch_execz .LBB1_59
; %bb.58:
	v_add_co_u32_e32 v0, vcc, v0, v2
	v_addc_co_u32_e32 v1, vcc, v1, v3, vcc
	v_lshlrev_b64 v[0:1], 2, v[0:1]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v2, s17
	v_add_co_u32_e32 v0, vcc, s16, v0
	v_addc_co_u32_e32 v1, vcc, v2, v1, vcc
	global_store_dword v[0:1], v16, off offset:896
.LBB1_59:
	s_endpgm
	.section	.rodata,#alloc
	.p2align	6
	.amdhsa_kernel _ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf
		.amdhsa_group_segment_fixed_size 0
		.amdhsa_private_segment_fixed_size 0
		.amdhsa_kernarg_size 48
		.amdhsa_user_sgpr_count 6
		.amdhsa_user_sgpr_private_segment_buffer 1
		.amdhsa_user_sgpr_dispatch_ptr 0
		.amdhsa_user_sgpr_queue_ptr 0
		.amdhsa_user_sgpr_kernarg_segment_ptr 1
		.amdhsa_user_sgpr_dispatch_id 0
		.amdhsa_user_sgpr_flat_scratch_init 0
		.amdhsa_user_sgpr_private_segment_size 0
		.amdhsa_system_sgpr_private_segment_wavefront_offset 0
		.amdhsa_system_sgpr_workgroup_id_x 1
		.amdhsa_system_sgpr_workgroup_id_y 1
		.amdhsa_system_sgpr_workgroup_id_z 0
		.amdhsa_system_sgpr_workgroup_info 0
		.amdhsa_system_vgpr_workitem_id 1
		.amdhsa_next_free_vgpr 42
		.amdhsa_next_free_sgpr 32
		.amdhsa_reserve_flat_scratch 0
		.amdhsa_reserve_xnack_mask 1
		.amdhsa_float_round_mode_32 0
		.amdhsa_float_round_mode_16_64 0
		.amdhsa_float_denorm_mode_32 3
		.amdhsa_float_denorm_mode_16_64 3
		.amdhsa_dx10_clamp 1
		.amdhsa_ieee_mode 1
		.amdhsa_fp16_overflow 0
		.amdhsa_exception_fp_ieee_invalid_op 0
		.amdhsa_exception_fp_denorm_src 0
		.amdhsa_exception_fp_ieee_div_zero 0
		.amdhsa_exception_fp_ieee_overflow 0
		.amdhsa_exception_fp_ieee_underflow 0
		.amdhsa_exception_fp_ieee_inexact 0
		.amdhsa_exception_int_div_zero 0
	.end_amdhsa_kernel
	.section	.text._ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf,#alloc,#execinstr
.Lfunc_end1:
	.size	_ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf, .Lfunc_end1-_ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf
                                        ; -- End function
	.section	.AMDGPU.csdata
; Kernel info:
; codeLenInByte = 3836
; NumSgprs: 34
; NumVgprs: 42
; ScratchSize: 0
; MemoryBound: 0
; FloatMode: 240
; IeeeMode: 1
; LDSByteSize: 0 bytes/workgroup (compile time only)
; SGPRBlocks: 4
; VGPRBlocks: 10
; NumSGPRsForWavesPerEU: 34
; NumVGPRsForWavesPerEU: 42
; Occupancy: 5
; WaveLimiterHint : 1
; COMPUTE_PGM_RSRC2:SCRATCH_EN: 0
; COMPUTE_PGM_RSRC2:USER_SGPR: 6
; COMPUTE_PGM_RSRC2:TRAP_HANDLER: 0
; COMPUTE_PGM_RSRC2:TGID_X_EN: 1
; COMPUTE_PGM_RSRC2:TGID_Y_EN: 1
; COMPUTE_PGM_RSRC2:TGID_Z_EN: 0
; COMPUTE_PGM_RSRC2:TIDIG_COMP_CNT: 1
	.section	.text._ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf,#alloc,#execinstr
	.globl	_ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf ; -- Begin function _ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf
	.p2align	8
	.type	_ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf,@function
_ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf: ; @_ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf
; %bb.0:
	s_load_dwordx2 s[2:3], s[4:5], 0x0
	s_mov_b32 s1, 0
	s_mov_b32 s0, s7
	s_mov_b32 s7, s1
	s_lshl_b64 s[6:7], s[6:7], 3
	v_mov_b32_e32 v2, s7
	v_add_co_u32_e32 v1, vcc, s6, v1
	v_addc_co_u32_e32 v2, vcc, 0, v2, vcc
	s_waitcnt lgkmcnt(0)
	s_ashr_i32 s7, s2, 31
	s_mov_b32 s6, s2
	v_cmp_gt_u64_e32 vcc, s[6:7], v[1:2]
	s_and_saveexec_b64 s[6:7], vcc
	s_cbranch_execz .LBB2_13
; %bb.1:
	s_load_dwordx2 s[8:9], s[4:5], 0x8
	s_load_dwordx2 s[6:7], s[4:5], 0x28
	v_lshlrev_b64 v[3:4], 2, v[1:2]
	s_lshl_b64 s[0:1], s[0:1], 6
	v_mov_b32_e32 v14, 0
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v5, s9
	v_add_co_u32_e32 v3, vcc, s8, v3
	v_addc_co_u32_e32 v4, vcc, v5, v4, vcc
	global_load_dwordx2 v[5:6], v[3:4], off
	v_mov_b32_e32 v4, s1
	v_add_co_u32_e32 v3, vcc, s0, v0
	v_addc_co_u32_e32 v4, vcc, 0, v4, vcc
	s_ashr_i32 s9, s3, 31
	s_mov_b32 s8, s3
	v_mov_b32_e32 v13, 0
	s_waitcnt vmcnt(0)
	v_cmp_lt_i32_e32 vcc, v5, v6
	s_and_saveexec_b64 s[10:11], vcc
	s_cbranch_execz .LBB2_9
; %bb.2:
	v_add_co_u32_e64 v7, s[0:1], 32, v3
	v_addc_co_u32_e64 v8, s[0:1], 0, v4, s[0:1]
	s_load_dwordx2 s[2:3], s[4:5], 0x10
	s_load_dwordx2 s[14:15], s[4:5], 0x18
	s_load_dwordx2 s[12:13], s[4:5], 0x20
	v_cmp_gt_u64_e64 s[0:1], s[8:9], v[7:8]
	v_ashrrev_i32_e32 v8, 31, v5
	v_mov_b32_e32 v7, v5
	v_lshlrev_b64 v[9:10], 2, v[7:8]
	s_waitcnt lgkmcnt(0)
	v_mov_b32_e32 v0, s3
	v_add_co_u32_e64 v7, s[2:3], s2, v9
	v_addc_co_u32_e64 v8, s[2:3], v0, v10, s[2:3]
	v_cmp_gt_u64_e32 vcc, s[8:9], v[3:4]
	v_mov_b32_e32 v0, s15
	v_add_co_u32_e64 v9, s[2:3], s14, v9
	v_addc_co_u32_e64 v10, s[2:3], v0, v10, s[2:3]
	s_mov_b64 s[4:5], 0
	v_mov_b32_e32 v13, 0
	v_mov_b32_e32 v14, 0
	s_branch .LBB2_4
.LBB2_3:                                ;   in Loop: Header=BB2_4 Depth=1
	s_or_b64 exec, exec, s[14:15]
	v_add_co_u32_e64 v7, s[2:3], 4, v7
	v_add_u32_e32 v5, 1, v5
	v_addc_co_u32_e64 v8, s[2:3], 0, v8, s[2:3]
	v_cmp_ge_i32_e64 s[2:3], v5, v6
	s_or_b64 s[4:5], s[2:3], s[4:5]
	v_add_co_u32_e64 v9, s[2:3], 4, v9
	v_addc_co_u32_e64 v10, s[2:3], 0, v10, s[2:3]
	s_andn2_b64 exec, exec, s[4:5]
	s_cbranch_execz .LBB2_8
.LBB2_4:                                ; =>This Inner Loop Header: Depth=1
	global_load_dword v11, v[7:8], off
	s_waitcnt vmcnt(1)
	global_load_dword v0, v[9:10], off
	s_waitcnt vmcnt(1)
	v_mad_i64_i32 v[11:12], s[2:3], v11, s8, 0
	s_and_saveexec_b64 s[14:15], vcc
	s_cbranch_execz .LBB2_6
; %bb.5:                                ;   in Loop: Header=BB2_4 Depth=1
	v_add_co_u32_e64 v15, s[2:3], v3, v11
	v_addc_co_u32_e64 v16, s[2:3], v4, v12, s[2:3]
	v_lshlrev_b64 v[15:16], 2, v[15:16]
	v_mov_b32_e32 v17, s13
	v_add_co_u32_e64 v15, s[2:3], s12, v15
	v_addc_co_u32_e64 v16, s[2:3], v17, v16, s[2:3]
	global_load_dword v15, v[15:16], off
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v14, v0, v15
.LBB2_6:                                ;   in Loop: Header=BB2_4 Depth=1
	s_or_b64 exec, exec, s[14:15]
	s_and_saveexec_b64 s[14:15], s[0:1]
	s_cbranch_execz .LBB2_3
; %bb.7:                                ;   in Loop: Header=BB2_4 Depth=1
	v_add_co_u32_e64 v11, s[2:3], v3, v11
	v_addc_co_u32_e64 v12, s[2:3], v4, v12, s[2:3]
	v_lshlrev_b64 v[11:12], 2, v[11:12]
	v_mov_b32_e32 v15, s13
	v_add_co_u32_e64 v11, s[2:3], s12, v11
	v_addc_co_u32_e64 v12, s[2:3], v15, v12, s[2:3]
	global_load_dword v11, v[11:12], off offset:128
	s_waitcnt vmcnt(0)
	v_fmac_f32_e32 v13, v0, v11
	s_branch .LBB2_3
.LBB2_8:
	s_or_b64 exec, exec, s[4:5]
.LBB2_9:
	s_or_b64 exec, exec, s[10:11]
	v_mul_lo_u32 v2, v2, s8
	v_mul_lo_u32 v5, v1, s9
	s_waitcnt vmcnt(0)
	v_mad_u64_u32 v[0:1], s[0:1], v1, s8, 0
	v_cmp_gt_u64_e32 vcc, s[8:9], v[3:4]
	v_add3_u32 v1, v1, v5, v2
	s_and_saveexec_b64 s[0:1], vcc
	s_cbranch_execz .LBB2_11
; %bb.10:
	v_add_co_u32_e32 v5, vcc, v3, v0
	v_addc_co_u32_e32 v6, vcc, v4, v1, vcc
	v_lshlrev_b64 v[5:6], 2, v[5:6]
	v_mov_b32_e32 v2, s7
	v_add_co_u32_e32 v5, vcc, s6, v5
	v_addc_co_u32_e32 v6, vcc, v2, v6, vcc
	global_store_dword v[5:6], v14, off
.LBB2_11:
	s_or_b64 exec, exec, s[0:1]
	v_add_co_u32_e32 v5, vcc, 32, v3
	v_addc_co_u32_e32 v6, vcc, 0, v4, vcc
	v_cmp_gt_u64_e32 vcc, s[8:9], v[5:6]
	s_and_b64 exec, exec, vcc
	s_cbranch_execz .LBB2_13
; %bb.12:
	v_add_co_u32_e32 v0, vcc, v3, v0
	v_addc_co_u32_e32 v1, vcc, v4, v1, vcc
	v_lshlrev_b64 v[0:1], 2, v[0:1]
	v_mov_b32_e32 v2, s7
	v_add_co_u32_e32 v0, vcc, s6, v0
	v_addc_co_u32_e32 v1, vcc, v2, v1, vcc
	global_store_dword v[0:1], v13, off offset:128
.LBB2_13:
	s_endpgm
	.section	.rodata,#alloc
	.p2align	6
	.amdhsa_kernel _ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf
		.amdhsa_group_segment_fixed_size 0
		.amdhsa_private_segment_fixed_size 0
		.amdhsa_kernarg_size 48
		.amdhsa_user_sgpr_count 6
		.amdhsa_user_sgpr_private_segment_buffer 1
		.amdhsa_user_sgpr_dispatch_ptr 0
		.amdhsa_user_sgpr_queue_ptr 0
		.amdhsa_user_sgpr_kernarg_segment_ptr 1
		.amdhsa_user_sgpr_dispatch_id 0
		.amdhsa_user_sgpr_flat_scratch_init 0
		.amdhsa_user_sgpr_private_segment_size 0
		.amdhsa_system_sgpr_private_segment_wavefront_offset 0
		.amdhsa_system_sgpr_workgroup_id_x 1
		.amdhsa_system_sgpr_workgroup_id_y 1
		.amdhsa_system_sgpr_workgroup_id_z 0
		.amdhsa_system_sgpr_workgroup_info 0
		.amdhsa_system_vgpr_workitem_id 1
		.amdhsa_next_free_vgpr 18
		.amdhsa_next_free_sgpr 16
		.amdhsa_reserve_flat_scratch 0
		.amdhsa_reserve_xnack_mask 1
		.amdhsa_float_round_mode_32 0
		.amdhsa_float_round_mode_16_64 0
		.amdhsa_float_denorm_mode_32 3
		.amdhsa_float_denorm_mode_16_64 3
		.amdhsa_dx10_clamp 1
		.amdhsa_ieee_mode 1
		.amdhsa_fp16_overflow 0
		.amdhsa_exception_fp_ieee_invalid_op 0
		.amdhsa_exception_fp_denorm_src 0
		.amdhsa_exception_fp_ieee_div_zero 0
		.amdhsa_exception_fp_ieee_overflow 0
		.amdhsa_exception_fp_ieee_underflow 0
		.amdhsa_exception_fp_ieee_inexact 0
		.amdhsa_exception_int_div_zero 0
	.end_amdhsa_kernel
	.section	.text._ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf,#alloc,#execinstr
.Lfunc_end2:
	.size	_ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf, .Lfunc_end2-_ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf
                                        ; -- End function
	.section	.AMDGPU.csdata
; Kernel info:
; codeLenInByte = 756
; NumSgprs: 18
; NumVgprs: 18
; ScratchSize: 0
; MemoryBound: 0
; FloatMode: 240
; IeeeMode: 1
; LDSByteSize: 0 bytes/workgroup (compile time only)
; SGPRBlocks: 2
; VGPRBlocks: 4
; NumSGPRsForWavesPerEU: 18
; NumVGPRsForWavesPerEU: 18
; Occupancy: 10
; WaveLimiterHint : 1
; COMPUTE_PGM_RSRC2:SCRATCH_EN: 0
; COMPUTE_PGM_RSRC2:USER_SGPR: 6
; COMPUTE_PGM_RSRC2:TRAP_HANDLER: 0
; COMPUTE_PGM_RSRC2:TGID_X_EN: 1
; COMPUTE_PGM_RSRC2:TGID_Y_EN: 1
; COMPUTE_PGM_RSRC2:TGID_Z_EN: 0
; COMPUTE_PGM_RSRC2:TIDIG_COMP_CNT: 1
	.ident	"clang version 15.0.0"
	.section	".note.GNU-stack"
	.addrsig
	.amdgpu_metadata
---
amdhsa.kernels:
  - .args:
      - .offset:         0
        .size:           4
        .value_kind:     by_value
      - .offset:         4
        .size:           4
        .value_kind:     by_value
      - .access:         read_only
        .address_space:  global
        .offset:         8
        .size:           8
        .value_kind:     global_buffer
      - .access:         read_only
        .address_space:  global
        .offset:         16
        .size:           8
        .value_kind:     global_buffer
      - .access:         read_only
        .address_space:  global
        .offset:         24
        .size:           8
        .value_kind:     global_buffer
      - .access:         read_only
        .address_space:  global
        .offset:         32
        .size:           8
        .value_kind:     global_buffer
      - .address_space:  global
        .offset:         40
        .size:           8
        .value_kind:     global_buffer
    .fp64_status:    0
    .group_segment_fixed_size: 0
    .kernarg_segment_align: 8
    .kernarg_segment_size: 48
    .language:       OpenCL C
    .language_version:
      - 2
      - 0
    .max_flat_workgroup_size: 256
    .name:           _ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf
    .private_segment_fixed_size: 0
    .sgpr_count:     22
    .sgpr_spill_count: 0
    .symbol:         _ZN12_GLOBAL__N_116csr_vector4_tileEiiPKiS1_PKfS3_Pf.kd
    .vgpr_count:     33
    .vgpr_spill_count: 0
    .wavefront_size: 64
  - .args:
      - .offset:         0
        .size:           4
        .value_kind:     by_value
      - .offset:         4
        .size:           4
        .value_kind:     by_value
      - .access:         read_only
        .address_space:  global
        .offset:         8
        .size:           8
        .value_kind:     global_buffer
      - .access:         read_only
        .address_space:  global
        .offset:         16
        .size:           8
        .value_kind:     global_buffer
      - .access:         read_only
        .address_space:  global
        .offset:         24
        .size:           8
        .value_kind:     global_buffer
      - .access:         read_only
        .address_space:  global
        .offset:         32
        .size:           8
        .value_kind:     global_buffer
      - .address_space:  global
        .offset:         40
        .size:           8
        .value_kind:     global_buffer
    .fp64_status:    0
    .group_segment_fixed_size: 0
    .kernarg_segment_align: 8
    .kernarg_segment_size: 48
    .language:       OpenCL C
    .language_version:
      - 2
      - 0
    .max_flat_workgroup_size: 256
    .name:           _ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf
    .private_segment_fixed_size: 0
    .sgpr_count:     34
    .sgpr_spill_count: 0
    .symbol:         _ZN12_GLOBAL__N_117csr_register_tileILi8EEEviiPKiS2_PKfS4_Pf.kd
    .vgpr_count:     42
    .vgpr_spill_count: 0
    .wavefront_size: 64
  - .args:
      - .offset:         0
        .size:           4
        .value_kind:     by_value
      - .offset:         4
        .size:           4
        .value_kind:     by_value
      - .access:         read_only
        .address_space:  global
        .offset:         8
        .size:           8
        .value_kind:     global_buffer
      - .access:         read_only
        .address_space:  global
        .offset:         16
        .size:           8
        .value_kind:     global_buffer
      - .access:         read_only
        .address_space:  global
        .offset:         24
        .size:           8
        .value_kind:     global_buffer
      - .access:         read_only
        .address_space:  global
        .offset:         32
        .size:           8
        .value_kind:     global_buffer
      - .address_space:  global
        .offset:         40
        .size:           8
        .value_kind:     global_buffer
    .fp64_status:    0
    .group_segment_fixed_size: 0
    .kernarg_segment_align: 8
    .kernarg_segment_size: 48
    .language:       OpenCL C
    .language_version:
      - 2
      - 0
    .max_flat_workgroup_size: 256
    .name:           _ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf
    .private_segment_fixed_size: 0
    .sgpr_count:     18
    .sgpr_spill_count: 0
    .symbol:         _ZN12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS2_PKfS4_Pf.kd
    .vgpr_count:     18
    .vgpr_spill_count: 0
    .wavefront_size: 64
amdhsa.target:   'amdgcn-amd-amdhsa--gfx906:sramecc+'
amdhsa.version:
  - 1
  - 1
...

	.end_amdgpu_metadata
