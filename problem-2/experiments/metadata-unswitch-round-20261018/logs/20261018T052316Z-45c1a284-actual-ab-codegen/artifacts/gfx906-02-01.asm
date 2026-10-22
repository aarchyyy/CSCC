
/root/private_data/p2-workspace-20261008/experiments/metadata-unswitch-round-20261018/artifacts/actual-ab-codegen-v2/gfx906-02-01.co:	file format elf64-amdgpu

Disassembly of section .text:

0000000000001000 <_Z21baseline_naive_kerneliiPKiS0_PKfS2_Pf>:
	s_load_dword s0, s[4:5], 0x4                               // 000000001000: C0020002 00000004
	s_load_dwordx2 s[2:3], s[6:7], 0x0                         // 000000001008: C0060083 00000000
	s_waitcnt lgkmcnt(0)                                       // 000000001010: BF8CC07F
	s_lshr_b32 s0, s0, 16                                      // 000000001014: 8F009000
	s_mul_i32 s8, s8, s0                                       // 000000001018: 92080008
	v_add_u32_e32 v3, s8, v1                                   // 00000000101C: 68060208
	v_cmp_gt_i32_e32 vcc, s2, v3                               // 000000001020: 7D880602
	s_and_saveexec_b64 s[0:1], vcc                             // 000000001024: BE80206A
	s_cbranch_execz 106                                        // 000000001028: BF88006A <_Z21baseline_naive_kerneliiPKiS0_PKfS2_Pf+0x1d4>
	v_cmp_gt_i32_e32 vcc, s3, v0                               // 00000000102C: 7D880003
	s_and_b64 exec, exec, vcc                                  // 000000001030: 86FE6A7E
	s_cbranch_execz 103                                        // 000000001034: BF880067 <_Z21baseline_naive_kerneliiPKiS0_PKfS2_Pf+0x1d4>
	v_ashrrev_i32_e32 v4, 31, v3                               // 000000001038: 2208069F
	s_load_dwordx2 s[0:1], s[6:7], 0x8                         // 00000000103C: C0060003 00000008
	s_load_dwordx2 s[8:9], s[6:7], 0x10                        // 000000001044: C0060203 00000010
	s_load_dwordx2 s[10:11], s[6:7], 0x18                      // 00000000104C: C0060283 00000018
	s_load_dwordx2 s[4:5], s[6:7], 0x20                        // 000000001054: C0060103 00000020
	v_lshlrev_b64 v[1:2], 2, v[3:4]                            // 00000000105C: D28F0001 00020682
	s_waitcnt lgkmcnt(0)                                       // 000000001064: BF8CC07F
	v_mov_b32_e32 v4, s1                                       // 000000001068: 7E080201
	v_add_co_u32_e32 v1, vcc, s0, v1                           // 00000000106C: 32020200
	v_addc_co_u32_e32 v2, vcc, v4, v2, vcc                     // 000000001070: 38040504
	global_load_dwordx2 v[1:2], v[1:2], off                    // 000000001074: DC548000 017F0001
	v_mul_lo_u32 v11, v3, s3                                   // 00000000107C: D285000B 00000703
	s_load_dwordx2 s[6:7], s[6:7], 0x28                        // 000000001084: C0060183 00000028
	v_mov_b32_e32 v7, s9                                       // 00000000108C: 7E0E0209
	v_mov_b32_e32 v8, s11                                      // 000000001090: 7E10020B
	s_waitcnt vmcnt(0)                                         // 000000001094: BF8C0F70
	v_ashrrev_i32_e32 v4, 31, v1                               // 000000001098: 2208029F
	v_mov_b32_e32 v3, v1                                       // 00000000109C: 7E060301
	v_lshlrev_b64 v[5:6], 2, v[3:4]                            // 0000000010A0: D28F0005 00020682
	v_cmp_lt_i32_e32 vcc, v1, v2                               // 0000000010A8: 7D820501
	v_add_co_u32_e64 v3, s[0:1], s8, v5                        // 0000000010AC: D1190003 00020A08
	v_addc_co_u32_e64 v4, s[0:1], v7, v6, s[0:1]               // 0000000010B4: D11C0004 00020D07
	v_add_co_u32_e64 v5, s[0:1], s10, v5                       // 0000000010BC: D1190005 00020A0A
	v_addc_co_u32_e64 v6, s[0:1], v8, v6, s[0:1]               // 0000000010C4: D11C0006 00020D08
	s_mov_b64 s[8:9], 0                                        // 0000000010CC: BE880180
	s_branch 19                                                // 0000000010D0: BF820013 <_Z21baseline_naive_kerneliiPKiS0_PKfS2_Pf+0x120>
	s_or_b64 exec, exec, s[10:11]                              // 0000000010D4: 87FE0A7E
	v_add_u32_e32 v7, v0, v11                                  // 0000000010D8: 680E1700
	v_ashrrev_i32_e32 v8, 31, v7                               // 0000000010DC: 22100E9F
	v_lshlrev_b64 v[7:8], 2, v[7:8]                            // 0000000010E0: D28F0007 00020E82
	s_waitcnt lgkmcnt(0)                                       // 0000000010E8: BF8CC07F
	v_mov_b32_e32 v9, s7                                       // 0000000010EC: 7E120207
	v_add_co_u32_e64 v7, s[0:1], s6, v7                        // 0000000010F0: D1190007 00020E06
	v_addc_co_u32_e64 v8, s[0:1], v9, v8, s[0:1]               // 0000000010F8: D11C0008 00021109
	v_add_u32_e32 v0, 32, v0                                   // 000000001100: 680000A0
	v_cmp_le_i32_e64 s[0:1], s3, v0                            // 000000001104: D0C30000 00020003
	s_or_b64 s[8:9], s[0:1], s[8:9]                            // 00000000110C: 87880800
	global_store_dword v[7:8], v12, off                        // 000000001110: DC708000 007F0C07
	s_andn2_b64 exec, exec, s[8:9]                             // 000000001118: 89FE087E
	s_cbranch_execz 45                                         // 00000000111C: BF88002D <_Z21baseline_naive_kerneliiPKiS0_PKfS2_Pf+0x1d4>
	v_mov_b32_e32 v12, 0                                       // 000000001120: 7E180280
	s_and_saveexec_b64 s[10:11], vcc                           // 000000001124: BE8A206A
	s_cbranch_execz 65514                                      // 000000001128: BF88FFEA <_Z21baseline_naive_kerneliiPKiS0_PKfS2_Pf+0xd4>
	v_mov_b32_e32 v8, v6                                       // 00000000112C: 7E100306
	v_mov_b32_e32 v10, v4                                      // 000000001130: 7E140304
	s_mov_b64 s[12:13], 0                                      // 000000001134: BE8C0180
	v_mov_b32_e32 v12, 0                                       // 000000001138: 7E180280
	v_mov_b32_e32 v7, v5                                       // 00000000113C: 7E0E0305
	v_mov_b32_e32 v9, v3                                       // 000000001140: 7E120303
	v_mov_b32_e32 v13, v1                                      // 000000001144: 7E1A0301
	global_load_dword v14, v[9:10], off                        // 000000001148: DC508000 0E7F0009
	global_load_dword v16, v[7:8], off                         // 000000001150: DC508000 107F0007
	v_mov_b32_e32 v17, s5                                      // 000000001158: 7E220205
	v_add_u32_e32 v13, 1, v13                                  // 00000000115C: 681A1A81
	s_waitcnt vmcnt(1)                                         // 000000001160: BF8C0F71
	v_mad_u64_u32 v[14:15], s[0:1], v14, s3, v[0:1]            // 000000001164: D1E8000E 0400070E
	v_ashrrev_i32_e32 v15, 31, v14                             // 00000000116C: 221E1C9F
	v_lshlrev_b64 v[14:15], 2, v[14:15]                        // 000000001170: D28F000E 00021C82
	v_add_co_u32_e64 v14, s[0:1], s4, v14                      // 000000001178: D119000E 00021C04
	v_addc_co_u32_e64 v15, s[0:1], v17, v15, s[0:1]            // 000000001180: D11C000F 00021F11
	global_load_dword v14, v[14:15], off                       // 000000001188: DC508000 0E7F000E
	v_add_co_u32_e64 v9, s[0:1], 4, v9                         // 000000001190: D1190009 00021284
	v_addc_co_u32_e64 v10, s[0:1], 0, v10, s[0:1]              // 000000001198: D11C000A 00021480
	v_add_co_u32_e64 v7, s[0:1], 4, v7                         // 0000000011A0: D1190007 00020E84
	v_addc_co_u32_e64 v8, s[0:1], 0, v8, s[0:1]                // 0000000011A8: D11C0008 00021080
	v_cmp_ge_i32_e64 s[0:1], v13, v2                           // 0000000011B0: D0C60000 0002050D
	s_or_b64 s[12:13], s[0:1], s[12:13]                        // 0000000011B8: 878C0C00
	s_waitcnt vmcnt(0)                                         // 0000000011BC: BF8C0F70
	v_fmac_f32_e32 v12, v16, v14                               // 0000000011C0: 76181D10
	s_andn2_b64 exec, exec, s[12:13]                           // 0000000011C4: 89FE0C7E
	s_cbranch_execnz 65503                                     // 0000000011C8: BF89FFDF <_Z21baseline_naive_kerneliiPKiS0_PKfS2_Pf+0x148>
	s_or_b64 exec, exec, s[12:13]                              // 0000000011CC: 87FE0C7E
	s_branch 65472                                             // 0000000011D0: BF82FFC0 <_Z21baseline_naive_kerneliiPKiS0_PKfS2_Pf+0xd4>
	s_endpgm                                                   // 0000000011D4: BF810000
		...

0000000000001200 <_ZN12_GLOBAL__N_111queue_delayEyPj>:
	v_or_b32_e32 v0, s6, v0                                    // 000000001200: 28000006
	v_cmp_eq_u32_e32 vcc, 0, v0                                // 000000001204: 7D940080
	s_and_saveexec_b64 s[0:1], vcc                             // 000000001208: BE80206A
	s_cbranch_execz 19                                         // 00000000120C: BF880013 <_ZN12_GLOBAL__N_111queue_delayEyPj+0x5c>
	s_load_dwordx4 s[0:3], s[4:5], 0x0                         // 000000001210: C00A0002 00000000
	s_mov_b32 s6, -1                                           // 000000001218: BE8600C1
	s_memtime s[4:5]                                           // 00000000121C: C0900100 00000000
	s_memtime s[8:9]                                           // 000000001224: C0900200 00000000
	s_waitcnt lgkmcnt(0)                                       // 00000000122C: BF8CC07F
	v_mov_b32_e32 v0, s0                                       // 000000001230: 7E000200
	v_mov_b32_e32 v1, s1                                       // 000000001234: 7E020201
	s_sub_u32 s8, s8, s4                                       // 000000001238: 80880408
	s_subb_u32 s9, s9, s5                                      // 00000000123C: 82890509
	v_cmp_lt_u64_e32 vcc, s[8:9], v[0:1]                       // 000000001240: 7DD20008
	s_add_i32 s6, s6, 1                                        // 000000001244: 81068106
	s_cbranch_vccnz 65526                                      // 000000001248: BF87FFF6 <_ZN12_GLOBAL__N_111queue_delayEyPj+0x24>
	v_mov_b32_e32 v0, 0                                        // 00000000124C: 7E000280
	v_mov_b32_e32 v1, s6                                       // 000000001250: 7E020206
	global_store_dword v0, v1, s[2:3]                          // 000000001254: DC708000 00020100
	s_endpgm                                                   // 00000000125C: BF810000
