
/root/private_data/p2-workspace-20261008/experiments/timing-round-20261018/artifacts/actual-ab-codegen-v2/gfx906-01-01.co:	file format elf64-amdgpu

Disassembly of section .text:

0000000000002000 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf>:
	s_load_dwordx2 s[0:1], s[4:5], 0x0                         // 000000002000: C0060002 00000000
	s_mov_b32 s3, 0                                            // 000000002008: BE830080
	s_mov_b32 s2, s7                                           // 00000000200C: BE820007
	s_mov_b32 s7, s3                                           // 000000002010: BE870003
	s_lshl_b64 s[6:7], s[6:7], 3                               // 000000002014: 8E868306
	v_mov_b32_e32 v2, s7                                       // 000000002018: 7E040207
	v_add_co_u32_e32 v4, vcc, s6, v1                           // 00000000201C: 32080206
	v_addc_co_u32_e32 v5, vcc, 0, v2, vcc                      // 000000002020: 380A0480
	s_waitcnt lgkmcnt(0)                                       // 000000002024: BF8CC07F
	s_ashr_i32 s7, s0, 31                                      // 000000002028: 90079F00
	s_mov_b32 s6, s0                                           // 00000000202C: BE860000
	v_cmp_gt_u64_e32 vcc, s[6:7], v[4:5]                       // 000000002030: 7DD80806
	s_and_saveexec_b64 s[6:7], vcc                             // 000000002034: BE86206A
	s_cbranch_execz 192                                        // 000000002038: BF8800C0 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x33c>
	s_lshl_b64 s[2:3], s[2:3], 7                               // 00000000203C: 8E828702
	v_lshlrev_b32_e32 v0, 2, v0                                // 000000002040: 24000082
	v_mov_b32_e32 v1, s3                                       // 000000002044: 7E020203
	v_add_co_u32_e32 v6, vcc, s2, v0                           // 000000002048: 320C0002
	v_addc_co_u32_e32 v7, vcc, 0, v1, vcc                      // 00000000204C: 380E0280
	s_ashr_i32 s3, s1, 31                                      // 000000002050: 90039F01
	s_mov_b32 s2, s1                                           // 000000002054: BE820001
	v_cmp_gt_u64_e32 vcc, s[2:3], v[6:7]                       // 000000002058: 7DD80C02
	s_and_b64 exec, exec, vcc                                  // 00000000205C: 86FE6A7E
	s_cbranch_execz 182                                        // 000000002060: BF8800B6 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x33c>
	s_load_dwordx2 s[0:1], s[4:5], 0x8                         // 000000002064: C0060002 00000008
	s_load_dwordx2 s[10:11], s[4:5], 0x10                      // 00000000206C: C0060282 00000010
	s_load_dwordx2 s[8:9], s[4:5], 0x18                        // 000000002074: C0060202 00000018
	s_load_dwordx2 s[6:7], s[4:5], 0x20                        // 00000000207C: C0060182 00000020
	v_lshlrev_b64 v[0:1], 2, v[4:5]                            // 000000002084: D28F0000 00020882
	s_waitcnt lgkmcnt(0)                                       // 00000000208C: BF8CC07F
	v_mov_b32_e32 v2, s1                                       // 000000002090: 7E040201
	v_add_co_u32_e32 v0, vcc, s0, v0                           // 000000002094: 32000000
	v_addc_co_u32_e32 v1, vcc, v2, v1, vcc                     // 000000002098: 38020302
	global_load_dwordx2 v[8:9], v[0:1], off                    // 00000000209C: DC548000 087F0000
	s_load_dwordx2 s[4:5], s[4:5], 0x28                        // 0000000020A4: C0060102 00000028
	v_mov_b32_e32 v0, 0                                        // 0000000020AC: 7E000280
	v_mov_b32_e32 v1, 0                                        // 0000000020B0: 7E020280
	v_mov_b32_e32 v2, 0                                        // 0000000020B4: 7E040280
	s_waitcnt vmcnt(0)                                         // 0000000020B8: BF8C0F70
	v_sub_u32_e32 v3, v9, v8                                   // 0000000020BC: 6A061109
	v_cmp_lt_i32_e32 vcc, 3, v3                                // 0000000020C0: 7D820683
	v_mov_b32_e32 v3, 0                                        // 0000000020C4: 7E060280
	s_and_saveexec_b64 s[12:13], vcc                           // 0000000020C8: BE8C206A
	s_cbranch_execz 90                                         // 0000000020CC: BF88005A <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x238>
	v_ashrrev_i32_e32 v1, 31, v8                               // 0000000020D0: 2202109F
	v_mov_b32_e32 v0, v8                                       // 0000000020D4: 7E000308
	v_lshlrev_b64 v[10:11], 2, v[0:1]                          // 0000000020D8: D28F000A 00020082
	v_sub_u32_e32 v8, 0, v8                                    // 0000000020E0: 6A101080
	s_mov_b64 s[14:15], 0                                      // 0000000020E4: BE8E0180
	v_mov_b32_e32 v0, 0                                        // 0000000020E8: 7E000280
	s_mov_b64 s[16:17], s[8:9]                                 // 0000000020EC: BE900108
	s_mov_b64 s[18:19], s[10:11]                               // 0000000020F0: BE92010A
	v_mov_b32_e32 v1, 0                                        // 0000000020F4: 7E020280
	v_mov_b32_e32 v2, 0                                        // 0000000020F8: 7E040280
	v_mov_b32_e32 v3, 0                                        // 0000000020FC: 7E060280
	v_mov_b32_e32 v13, s19                                     // 000000002100: 7E1A0213
	v_add_co_u32_e64 v12, s[0:1], s18, v10                     // 000000002104: D119000C 00021412
	v_mov_b32_e32 v14, s17                                     // 00000000210C: 7E1C0211
	v_add_co_u32_e32 v28, vcc, s16, v10                        // 000000002110: 32381410
	v_addc_co_u32_e64 v13, s[0:1], v13, v11, s[0:1]            // 000000002114: D11C000D 0002170D
	v_addc_co_u32_e32 v29, vcc, v14, v11, vcc                  // 00000000211C: 383A170E
	global_load_dwordx4 v[12:15], v[12:13], off                // 000000002120: DC5C8000 0C7F000C
	v_mov_b32_e32 v32, s7                                      // 000000002128: 7E400207
	s_add_u32 s18, s18, 16                                     // 00000000212C: 80129012
	v_add_u32_e32 v8, -4, v8                                   // 000000002130: 681010C4
	s_addc_u32 s19, s19, 0                                     // 000000002134: 82138013
	s_add_u32 s16, s16, 16                                     // 000000002138: 80109010
	s_addc_u32 s17, s17, 0                                     // 00000000213C: 82118011
	s_waitcnt vmcnt(0)                                         // 000000002140: BF8C0F70
	v_mad_i64_i32 v[16:17], s[0:1], v12, s2, v[6:7]            // 000000002144: D1E90010 0418050C
	v_mad_i64_i32 v[12:13], s[0:1], v13, s2, v[6:7]            // 00000000214C: D1E9000C 0418050D
	v_lshlrev_b64 v[16:17], 2, v[16:17]                        // 000000002154: D28F0010 00022082
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 00000000215C: D28F000C 00021882
	v_add_co_u32_e32 v30, vcc, s6, v16                         // 000000002164: 323C2006
	v_addc_co_u32_e32 v31, vcc, v32, v17, vcc                  // 000000002168: 383E2320
	v_add_co_u32_e32 v12, vcc, s6, v12                         // 00000000216C: 32181806
	v_addc_co_u32_e32 v13, vcc, v32, v13, vcc                  // 000000002170: 381A1B20
	global_load_dwordx4 v[16:19], v[28:29], off                // 000000002174: DC5C8000 107F001C
	global_load_dwordx4 v[20:23], v[30:31], off                // 00000000217C: DC5C8000 147F001E
	global_load_dwordx4 v[24:27], v[12:13], off                // 000000002184: DC5C8000 187F000C
	v_mad_i64_i32 v[12:13], s[0:1], v14, s2, v[6:7]            // 00000000218C: D1E9000C 0418050E
	v_mad_i64_i32 v[14:15], s[0:1], v15, s2, v[6:7]            // 000000002194: D1E9000E 0418050F
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 00000000219C: D28F000C 00021882
	v_add_co_u32_e32 v28, vcc, s6, v12                         // 0000000021A4: 32381806
	v_addc_co_u32_e32 v29, vcc, v32, v13, vcc                  // 0000000021A8: 383A1B20
	v_lshlrev_b64 v[12:13], 2, v[14:15]                        // 0000000021AC: D28F000C 00021C82
	v_add_co_u32_e32 v30, vcc, s6, v12                         // 0000000021B4: 323C1806
	v_addc_co_u32_e32 v31, vcc, v32, v13, vcc                  // 0000000021B8: 383E1B20
	s_waitcnt vmcnt(1)                                         // 0000000021BC: BF8C0F71
	v_fmac_f32_e32 v0, v16, v20                                // 0000000021C0: 76002910
	v_fmac_f32_e32 v1, v16, v21                                // 0000000021C4: 76022B10
	v_fmac_f32_e32 v2, v16, v22                                // 0000000021C8: 76042D10
	v_fmac_f32_e32 v3, v16, v23                                // 0000000021CC: 76062F10
	global_load_dwordx4 v[12:15], v[28:29], off                // 0000000021D0: DC5C8000 0C7F001C
	global_load_dwordx4 v[20:23], v[30:31], off                // 0000000021D8: DC5C8000 147F001E
	s_waitcnt vmcnt(2)                                         // 0000000021E0: BF8C0F72
	v_fmac_f32_e32 v0, v17, v24                                // 0000000021E4: 76003111
	v_fmac_f32_e32 v1, v17, v25                                // 0000000021E8: 76023311
	v_fmac_f32_e32 v2, v17, v26                                // 0000000021EC: 76043511
	v_fmac_f32_e32 v3, v17, v27                                // 0000000021F0: 76063711
	v_add_u32_e32 v16, v9, v8                                  // 0000000021F4: 68201109
	v_cmp_gt_i32_e32 vcc, 4, v16                               // 0000000021F8: 7D882084
	s_or_b64 s[14:15], vcc, s[14:15]                           // 0000000021FC: 878E0E6A
	s_waitcnt vmcnt(1)                                         // 000000002200: BF8C0F71
	v_fmac_f32_e32 v0, v18, v12                                // 000000002204: 76001912
	v_fmac_f32_e32 v1, v18, v13                                // 000000002208: 76021B12
	v_fmac_f32_e32 v2, v18, v14                                // 00000000220C: 76041D12
	v_fmac_f32_e32 v3, v18, v15                                // 000000002210: 76061F12
	s_waitcnt vmcnt(0)                                         // 000000002214: BF8C0F70
	v_fmac_f32_e32 v0, v19, v20                                // 000000002218: 76002913
	v_fmac_f32_e32 v1, v19, v21                                // 00000000221C: 76022B13
	v_fmac_f32_e32 v2, v19, v22                                // 000000002220: 76042D13
	v_fmac_f32_e32 v3, v19, v23                                // 000000002224: 76062F13
	s_andn2_b64 exec, exec, s[14:15]                           // 000000002228: 89FE0E7E
	s_cbranch_execnz 65460                                     // 00000000222C: BF89FFB4 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x100>
	s_or_b64 exec, exec, s[14:15]                              // 000000002230: 87FE0E7E
	v_sub_u32_e32 v8, 0, v8                                    // 000000002234: 6A101080
	s_or_b64 exec, exec, s[12:13]                              // 000000002238: 87FE0C7E
	v_cmp_lt_i32_e32 vcc, v8, v9                               // 00000000223C: 7D821308
	s_and_saveexec_b64 s[0:1], vcc                             // 000000002240: BE80206A
	s_cbranch_execz 40                                         // 000000002244: BF880028 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x2e8>
	v_ashrrev_i32_e32 v11, 31, v8                              // 000000002248: 2216109F
	v_mov_b32_e32 v10, v8                                      // 00000000224C: 7E140308
	v_lshlrev_b64 v[12:13], 2, v[10:11]                        // 000000002250: D28F000C 00021482
	v_mov_b32_e32 v11, s11                                     // 000000002258: 7E16020B
	v_add_co_u32_e32 v10, vcc, s10, v12                        // 00000000225C: 3214180A
	v_addc_co_u32_e32 v11, vcc, v11, v13, vcc                  // 000000002260: 38161B0B
	v_mov_b32_e32 v14, s9                                      // 000000002264: 7E1C0209
	v_add_co_u32_e32 v12, vcc, s8, v12                         // 000000002268: 32181808
	v_addc_co_u32_e32 v13, vcc, v14, v13, vcc                  // 00000000226C: 381A1B0E
	s_mov_b64 s[8:9], 0                                        // 000000002270: BE880180
	global_load_dword v14, v[10:11], off                       // 000000002274: DC508000 0E7F000A
	global_load_dword v18, v[12:13], off                       // 00000000227C: DC508000 127F000C
	v_mov_b32_e32 v16, s7                                      // 000000002284: 7E200207
	v_add_u32_e32 v8, 1, v8                                    // 000000002288: 68101081
	s_waitcnt vmcnt(1)                                         // 00000000228C: BF8C0F71
	v_mad_i64_i32 v[14:15], s[10:11], v14, s2, v[6:7]          // 000000002290: D1E90A0E 0418050E
	v_lshlrev_b64 v[14:15], 2, v[14:15]                        // 000000002298: D28F000E 00021C82
	v_add_co_u32_e32 v14, vcc, s6, v14                         // 0000000022A0: 321C1C06
	v_addc_co_u32_e32 v15, vcc, v16, v15, vcc                  // 0000000022A4: 381E1F10
	global_load_dwordx4 v[14:17], v[14:15], off                // 0000000022A8: DC5C8000 0E7F000E
	v_add_co_u32_e32 v10, vcc, 4, v10                          // 0000000022B0: 32141484
	v_addc_co_u32_e32 v11, vcc, 0, v11, vcc                    // 0000000022B4: 38161680
	v_add_co_u32_e32 v12, vcc, 4, v12                          // 0000000022B8: 32181884
	v_addc_co_u32_e32 v13, vcc, 0, v13, vcc                    // 0000000022BC: 381A1A80
	v_cmp_ge_i32_e32 vcc, v8, v9                               // 0000000022C0: 7D8C1308
	s_or_b64 s[8:9], vcc, s[8:9]                               // 0000000022C4: 8788086A
	s_waitcnt vmcnt(0)                                         // 0000000022C8: BF8C0F70
	v_fmac_f32_e32 v0, v18, v14                                // 0000000022CC: 76001D12
	v_fmac_f32_e32 v1, v18, v15                                // 0000000022D0: 76021F12
	v_fmac_f32_e32 v2, v18, v16                                // 0000000022D4: 76042112
	v_fmac_f32_e32 v3, v18, v17                                // 0000000022D8: 76062312
	s_andn2_b64 exec, exec, s[8:9]                             // 0000000022DC: 89FE087E
	s_cbranch_execnz 65508                                     // 0000000022E0: BF89FFE4 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x274>
	s_or_b64 exec, exec, s[8:9]                                // 0000000022E4: 87FE087E
	s_or_b64 exec, exec, s[0:1]                                // 0000000022E8: 87FE007E
	v_mul_lo_u32 v8, v5, s2                                    // 0000000022EC: D2850008 00000505
	v_mul_lo_u32 v9, v4, s3                                    // 0000000022F4: D2850009 00000704
	v_mad_u64_u32 v[4:5], s[0:1], v4, s2, 0                    // 0000000022FC: D1E80004 02000504
	v_add3_u32 v5, v5, v9, v8                                  // 000000002304: D1FF0005 04221305
	v_lshlrev_b64 v[4:5], 2, v[4:5]                            // 00000000230C: D28F0004 00020882
	s_waitcnt lgkmcnt(0)                                       // 000000002314: BF8CC07F
	v_mov_b32_e32 v8, s5                                       // 000000002318: 7E100205
	v_add_co_u32_e32 v9, vcc, s4, v4                           // 00000000231C: 32120804
	v_addc_co_u32_e32 v8, vcc, v8, v5, vcc                     // 000000002320: 38100B08
	v_lshlrev_b64 v[4:5], 2, v[6:7]                            // 000000002324: D28F0004 00020C82
	v_add_co_u32_e32 v4, vcc, v9, v4                           // 00000000232C: 32080909
	v_addc_co_u32_e32 v5, vcc, v8, v5, vcc                     // 000000002330: 380A0B08
	global_store_dwordx4 v[4:5], v[0:3], off                   // 000000002334: DC7C8000 007F0004
	s_endpgm                                                   // 00000000233C: BF810000
		...

0000000000002400 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf>:
	s_load_dwordx2 s[0:1], s[4:5], 0x0                         // 000000002400: C0060002 00000000
	s_mov_b32 s3, 0                                            // 000000002408: BE830080
	s_mov_b32 s2, s7                                           // 00000000240C: BE820007
	s_mov_b32 s7, s3                                           // 000000002410: BE870003
	s_lshl_b64 s[6:7], s[6:7], 3                               // 000000002414: 8E868306
	v_mov_b32_e32 v2, s7                                       // 000000002418: 7E040207
	v_add_co_u32_e32 v8, vcc, s6, v1                           // 00000000241C: 32100206
	v_addc_co_u32_e32 v9, vcc, 0, v2, vcc                      // 000000002420: 38120480
	s_waitcnt lgkmcnt(0)                                       // 000000002424: BF8CC07F
	s_ashr_i32 s7, s0, 31                                      // 000000002428: 90079F00
	s_mov_b32 s6, s0                                           // 00000000242C: BE860000
	v_cmp_gt_u64_e32 vcc, s[6:7], v[8:9]                       // 000000002430: 7DD81006
	s_and_saveexec_b64 s[6:7], vcc                             // 000000002434: BE86206A
	s_cbranch_execz 221                                        // 000000002438: BF8800DD <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x3b0>
	s_lshl_b64 s[2:3], s[2:3], 8                               // 00000000243C: 8E828802
	v_lshlrev_b32_e32 v0, 2, v0                                // 000000002440: 24000082
	v_mov_b32_e32 v1, s3                                       // 000000002444: 7E020203
	v_add_co_u32_e32 v10, vcc, s2, v0                          // 000000002448: 32140002
	v_addc_co_u32_e32 v11, vcc, 0, v1, vcc                     // 00000000244C: 38160280
	s_ashr_i32 s7, s1, 31                                      // 000000002450: 90079F01
	s_mov_b32 s6, s1                                           // 000000002454: BE860001
	v_cmp_gt_u64_e32 vcc, s[6:7], v[10:11]                     // 000000002458: 7DD81406
	s_and_b64 exec, exec, vcc                                  // 00000000245C: 86FE6A7E
	s_cbranch_execz 211                                        // 000000002460: BF8800D3 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x3b0>
	s_load_dwordx2 s[0:1], s[4:5], 0x8                         // 000000002464: C0060002 00000008
	s_load_dwordx2 s[8:9], s[4:5], 0x28                        // 00000000246C: C0060202 00000028
	v_lshlrev_b64 v[0:1], 2, v[8:9]                            // 000000002474: D28F0000 00021082
	v_mov_b32_e32 v7, 0                                        // 00000000247C: 7E0E0280
	v_mov_b32_e32 v6, 0                                        // 000000002480: 7E0C0280
	s_waitcnt lgkmcnt(0)                                       // 000000002484: BF8CC07F
	v_mov_b32_e32 v2, s1                                       // 000000002488: 7E040201
	v_add_co_u32_e32 v0, vcc, s0, v0                           // 00000000248C: 32000000
	v_addc_co_u32_e32 v1, vcc, v2, v1, vcc                     // 000000002490: 38020302
	global_load_dwordx2 v[12:13], v[0:1], off                  // 000000002494: DC548000 0C7F0000
	v_add_co_u32_e32 v14, vcc, 0x80, v10                       // 00000000249C: 321C14FF 00000080
	v_addc_co_u32_e32 v15, vcc, 0, v11, vcc                    // 0000000024A4: 381E1680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[14:15]                     // 0000000024A8: 7DD81C06
	v_cmp_le_u64_e64 s[0:1], s[6:7], v[14:15]                  // 0000000024AC: D0EB0000 00021C06
	v_mov_b32_e32 v5, 0                                        // 0000000024B4: 7E0A0280
	v_mov_b32_e32 v4, 0                                        // 0000000024B8: 7E080280
	v_mov_b32_e32 v3, 0                                        // 0000000024BC: 7E060280
	v_mov_b32_e32 v2, v7                                       // 0000000024C0: 7E040307
	v_mov_b32_e32 v1, v7                                       // 0000000024C4: 7E020307
	v_mov_b32_e32 v0, v7                                       // 0000000024C8: 7E000307
	s_waitcnt vmcnt(0)                                         // 0000000024CC: BF8C0F70
	v_cmp_lt_i32_e64 s[2:3], v12, v13                          // 0000000024D0: D0C10002 00021B0C
	s_and_saveexec_b64 s[10:11], s[2:3]                        // 0000000024D8: BE8A2002
	s_cbranch_execz 152                                        // 0000000024DC: BF880098 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x340>
	s_load_dwordx2 s[14:15], s[4:5], 0x10                      // 0000000024E0: C0060382 00000010
	s_load_dwordx2 s[12:13], s[4:5], 0x18                      // 0000000024E8: C0060302 00000018
	s_load_dwordx2 s[2:3], s[4:5], 0x20                        // 0000000024F0: C0060082 00000020
	s_and_saveexec_b64 s[4:5], s[0:1]                          // 0000000024F8: BE842000
	s_xor_b64 s[4:5], exec, s[4:5]                             // 0000000024FC: 8884047E
	s_cbranch_execz 62                                         // 000000002500: BF88003E <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x1fc>
	v_lshlrev_b64 v[0:1], 2, v[10:11]                          // 000000002504: D28F0000 00021482
	s_waitcnt lgkmcnt(0)                                       // 00000000250C: BF8CC07F
	v_mov_b32_e32 v2, s3                                       // 000000002510: 7E040203
	v_add_co_u32_e64 v14, s[0:1], s2, v0                       // 000000002514: D119000E 00020002
	v_addc_co_u32_e64 v15, s[0:1], v2, v1, s[0:1]              // 00000000251C: D11C000F 00020302
	v_ashrrev_i32_e32 v1, 31, v12                              // 000000002524: 2202189F
	v_mov_b32_e32 v0, v12                                      // 000000002528: 7E00030C
	v_lshlrev_b64 v[0:1], 2, v[0:1]                            // 00000000252C: D28F0000 00020082
	v_mov_b32_e32 v2, s15                                      // 000000002534: 7E04020F
	v_add_co_u32_e64 v4, s[0:1], s14, v0                       // 000000002538: D1190004 0002000E
	v_addc_co_u32_e64 v5, s[0:1], v2, v1, s[0:1]               // 000000002540: D11C0005 00020302
	v_mov_b32_e32 v2, s13                                      // 000000002548: 7E04020D
	v_add_co_u32_e64 v6, s[0:1], s12, v0                       // 00000000254C: D1190006 0002000C
	v_mov_b32_e32 v0, 0                                        // 000000002554: 7E000280
	v_addc_co_u32_e64 v7, s[0:1], v2, v1, s[0:1]               // 000000002558: D11C0007 00020302
	s_mov_b64 s[16:17], 0                                      // 000000002560: BE900180
	v_mov_b32_e32 v1, v0                                       // 000000002564: 7E020300
	v_mov_b32_e32 v2, v0                                       // 000000002568: 7E040300
	v_mov_b32_e32 v3, v0                                       // 00000000256C: 7E060300
	global_load_dword v16, v[4:5], off                         // 000000002570: DC508000 107F0004
	global_load_dword v20, v[6:7], off                         // 000000002578: DC508000 147F0006
	v_add_u32_e32 v12, 1, v12                                  // 000000002580: 68181881
	s_waitcnt vmcnt(1)                                         // 000000002584: BF8C0F71
	v_mad_i64_i32 v[16:17], s[0:1], v16, s6, 0                 // 000000002588: D1E90010 02000D10
	v_lshlrev_b64 v[16:17], 2, v[16:17]                        // 000000002590: D28F0010 00022082
	v_add_co_u32_e64 v16, s[0:1], v14, v16                     // 000000002598: D1190010 0002210E
	v_addc_co_u32_e64 v17, s[0:1], v15, v17, s[0:1]            // 0000000025A0: D11C0011 0002230F
	global_load_dwordx4 v[16:19], v[16:17], off                // 0000000025A8: DC5C8000 107F0010
	v_add_co_u32_e64 v4, s[0:1], 4, v4                         // 0000000025B0: D1190004 00020884
	v_addc_co_u32_e64 v5, s[0:1], 0, v5, s[0:1]                // 0000000025B8: D11C0005 00020A80
	v_add_co_u32_e64 v6, s[0:1], 4, v6                         // 0000000025C0: D1190006 00020C84
	v_addc_co_u32_e64 v7, s[0:1], 0, v7, s[0:1]                // 0000000025C8: D11C0007 00020E80
	v_cmp_ge_i32_e64 s[0:1], v12, v13                          // 0000000025D0: D0C60000 00021B0C
	s_or_b64 s[16:17], s[0:1], s[16:17]                        // 0000000025D8: 87901000
	s_waitcnt vmcnt(0)                                         // 0000000025DC: BF8C0F70
	v_fmac_f32_e32 v0, v20, v16                                // 0000000025E0: 76002114
	v_fmac_f32_e32 v1, v20, v17                                // 0000000025E4: 76022314
	v_fmac_f32_e32 v2, v20, v18                                // 0000000025E8: 76042514
	v_fmac_f32_e32 v3, v20, v19                                // 0000000025EC: 76062714
	s_andn2_b64 exec, exec, s[16:17]                           // 0000000025F0: 89FE107E
	s_cbranch_execnz 65502                                     // 0000000025F4: BF89FFDE <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x170>
	s_or_b64 exec, exec, s[16:17]                              // 0000000025F8: 87FE107E
	s_or_saveexec_b64 s[4:5], s[4:5]                           // 0000000025FC: BE842104
	v_mov_b32_e32 v4, 0                                        // 000000002600: 7E080280
	v_mov_b32_e32 v5, 0                                        // 000000002604: 7E0A0280
	v_mov_b32_e32 v6, 0                                        // 000000002608: 7E0C0280
	v_mov_b32_e32 v7, 0                                        // 00000000260C: 7E0E0280
	s_xor_b64 exec, exec, s[4:5]                               // 000000002610: 88FE047E
	s_cbranch_execz 73                                         // 000000002614: BF880049 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x33c>
	v_ashrrev_i32_e32 v1, 31, v12                              // 000000002618: 2202189F
	v_mov_b32_e32 v0, v12                                      // 00000000261C: 7E00030C
	v_lshlrev_b64 v[0:1], 2, v[0:1]                            // 000000002620: D28F0000 00020082
	s_waitcnt lgkmcnt(0)                                       // 000000002628: BF8CC07F
	v_mov_b32_e32 v2, s15                                      // 00000000262C: 7E04020F
	v_add_co_u32_e64 v14, s[0:1], s14, v0                      // 000000002630: D119000E 0002000E
	v_addc_co_u32_e64 v15, s[0:1], v2, v1, s[0:1]              // 000000002638: D11C000F 00020302
	v_mov_b32_e32 v2, s13                                      // 000000002640: 7E04020D
	v_add_co_u32_e64 v16, s[0:1], s12, v0                      // 000000002644: D1190010 0002000C
	v_mov_b32_e32 v0, 0                                        // 00000000264C: 7E000280
	v_lshlrev_b64 v[18:19], 2, v[10:11]                        // 000000002650: D28F0012 00021482
	v_addc_co_u32_e64 v17, s[0:1], v2, v1, s[0:1]              // 000000002658: D11C0011 00020302
	s_mov_b64 s[12:13], 0                                      // 000000002660: BE8C0180
	v_mov_b32_e32 v1, v0                                       // 000000002664: 7E020300
	v_mov_b32_e32 v2, v0                                       // 000000002668: 7E040300
	v_mov_b32_e32 v3, v0                                       // 00000000266C: 7E060300
	v_mov_b32_e32 v4, v0                                       // 000000002670: 7E080300
	v_mov_b32_e32 v5, v0                                       // 000000002674: 7E0A0300
	v_mov_b32_e32 v6, v0                                       // 000000002678: 7E0C0300
	v_mov_b32_e32 v7, v0                                       // 00000000267C: 7E0E0300
	global_load_dword v20, v[14:15], off                       // 000000002680: DC508000 147F000E
	v_mov_b32_e32 v22, s3                                      // 000000002688: 7E2C0203
	global_load_dword v30, v[16:17], off                       // 00000000268C: DC508000 1E7F0010
	v_add_u32_e32 v12, 1, v12                                  // 000000002694: 68181881
	s_waitcnt vmcnt(1)                                         // 000000002698: BF8C0F71
	v_mad_i64_i32 v[20:21], s[0:1], v20, s6, 0                 // 00000000269C: D1E90014 02000D14
	v_lshlrev_b64 v[20:21], 2, v[20:21]                        // 0000000026A4: D28F0014 00022882
	v_add_co_u32_e64 v20, s[0:1], s2, v20                      // 0000000026AC: D1190014 00022802
	v_addc_co_u32_e64 v21, s[0:1], v22, v21, s[0:1]            // 0000000026B4: D11C0015 00022B16
	v_add_co_u32_e64 v28, s[0:1], v20, v18                     // 0000000026BC: D119001C 00022514
	v_addc_co_u32_e64 v29, s[0:1], v21, v19, s[0:1]            // 0000000026C4: D11C001D 00022715
	global_load_dwordx4 v[20:23], v[28:29], off offset:512     // 0000000026CC: DC5C8200 147F001C
	global_load_dwordx4 v[24:27], v[28:29], off                // 0000000026D4: DC5C8000 187F001C
	v_add_co_u32_e64 v14, s[0:1], 4, v14                       // 0000000026DC: D119000E 00021C84
	v_addc_co_u32_e64 v15, s[0:1], 0, v15, s[0:1]              // 0000000026E4: D11C000F 00021E80
	v_add_co_u32_e64 v16, s[0:1], 4, v16                       // 0000000026EC: D1190010 00022084
	v_addc_co_u32_e64 v17, s[0:1], 0, v17, s[0:1]              // 0000000026F4: D11C0011 00022280
	v_cmp_ge_i32_e64 s[0:1], v12, v13                          // 0000000026FC: D0C60000 00021B0C
	s_or_b64 s[12:13], s[0:1], s[12:13]                        // 000000002704: 878C0C00
	s_waitcnt vmcnt(1)                                         // 000000002708: BF8C0F71
	v_fmac_f32_e32 v4, v30, v20                                // 00000000270C: 7608291E
	v_fmac_f32_e32 v5, v30, v21                                // 000000002710: 760A2B1E
	v_fmac_f32_e32 v6, v30, v22                                // 000000002714: 760C2D1E
	v_fmac_f32_e32 v7, v30, v23                                // 000000002718: 760E2F1E
	s_waitcnt vmcnt(0)                                         // 00000000271C: BF8C0F70
	v_fmac_f32_e32 v0, v30, v24                                // 000000002720: 7600311E
	v_fmac_f32_e32 v1, v30, v25                                // 000000002724: 7602331E
	v_fmac_f32_e32 v2, v30, v26                                // 000000002728: 7604351E
	v_fmac_f32_e32 v3, v30, v27                                // 00000000272C: 7606371E
	s_andn2_b64 exec, exec, s[12:13]                           // 000000002730: 89FE0C7E
	s_cbranch_execnz 65490                                     // 000000002734: BF89FFD2 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x280>
	s_or_b64 exec, exec, s[12:13]                              // 000000002738: 87FE0C7E
	s_or_b64 exec, exec, s[4:5]                                // 00000000273C: 87FE047E
	s_or_b64 exec, exec, s[10:11]                              // 000000002740: 87FE0A7E
	v_mul_lo_u32 v12, v9, s6                                   // 000000002744: D285000C 00000D09
	v_mul_lo_u32 v13, v8, s7                                   // 00000000274C: D285000D 00000F08
	v_mad_u64_u32 v[8:9], s[0:1], v8, s6, 0                    // 000000002754: D1E80008 02000D08
	v_add3_u32 v9, v9, v13, v12                                // 00000000275C: D1FF0009 04321B09
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 000000002764: D28F0008 00021082
	v_mov_b32_e32 v12, s9                                      // 00000000276C: 7E180209
	v_add_co_u32_e64 v13, s[0:1], s8, v8                       // 000000002770: D119000D 00021008
	v_addc_co_u32_e64 v12, s[0:1], v12, v9, s[0:1]             // 000000002778: D11C000C 0002130C
	v_lshlrev_b64 v[8:9], 2, v[10:11]                          // 000000002780: D28F0008 00021482
	v_add_co_u32_e64 v8, s[0:1], v13, v8                       // 000000002788: D1190008 0002110D
	v_addc_co_u32_e64 v9, s[0:1], v12, v9, s[0:1]              // 000000002790: D11C0009 0002130C
	global_store_dwordx4 v[8:9], v[0:3], off                   // 000000002798: DC7C8000 007F0008
	s_and_b64 exec, exec, vcc                                  // 0000000027A0: 86FE6A7E
	s_cbranch_execz 2                                          // 0000000027A4: BF880002 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x3b0>
	global_store_dwordx4 v[8:9], v[4:7], off offset:512        // 0000000027A8: DC7C8200 007F0408
	s_endpgm                                                   // 0000000027B0: BF810000
		...

0000000000002800 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf>:
	s_load_dwordx2 s[0:1], s[4:5], 0x0                         // 000000002800: C0060002 00000000
	v_lshl_add_u32 v1, s6, 2, v1                               // 000000002808: D1FD0001 04050406
	v_readfirstlane_b32 s6, v1                                 // 000000002810: 7E0C0501
	s_waitcnt lgkmcnt(0)                                       // 000000002814: BF8CC07F
	s_cmp_ge_u32 s6, s0                                        // 000000002818: BF090006
	s_cbranch_scc1 167                                         // 00000000281C: BF8500A7 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0x2bc>
	s_mov_b32 s2, s7                                           // 000000002820: BE820007
	s_mov_b32 s3, 0                                            // 000000002824: BE830080
	s_lshl_b64 s[2:3], s[2:3], 8                               // 000000002828: 8E828802
	v_lshlrev_b32_e32 v0, 2, v0                                // 00000000282C: 24000082
	v_mov_b32_e32 v1, s3                                       // 000000002830: 7E020203
	v_add_co_u32_e32 v4, vcc, s2, v0                           // 000000002834: 32080002
	v_addc_co_u32_e32 v5, vcc, 0, v1, vcc                      // 000000002838: 380A0280
	s_ashr_i32 s9, s1, 31                                      // 00000000283C: 90099F01
	s_mov_b32 s8, s1                                           // 000000002840: BE880001
	v_cmp_gt_u64_e32 vcc, s[8:9], v[4:5]                       // 000000002844: 7DD80808
	s_and_saveexec_b64 s[0:1], vcc                             // 000000002848: BE80206A
	s_cbranch_execz 155                                        // 00000000284C: BF88009B <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0x2bc>
	s_load_dwordx2 s[0:1], s[4:5], 0x8                         // 000000002850: C0060002 00000008
	s_load_dwordx2 s[18:19], s[4:5], 0x10                      // 000000002858: C0060482 00000010
	s_load_dwordx2 s[16:17], s[4:5], 0x18                      // 000000002860: C0060402 00000018
	s_load_dwordx2 s[12:13], s[4:5], 0x20                      // 000000002868: C0060302 00000020
	s_ashr_i32 s7, s6, 31                                      // 000000002870: 90079F06
	s_lshl_b64 s[2:3], s[6:7], 2                               // 000000002874: 8E828206
	s_waitcnt lgkmcnt(0)                                       // 000000002878: BF8CC07F
	s_add_u32 s0, s0, s2                                       // 00000000287C: 80000200
	s_addc_u32 s1, s1, s3                                      // 000000002880: 82010301
	s_load_dwordx2 s[14:15], s[0:1], 0x0                       // 000000002884: C0060380 00000000
	s_load_dwordx2 s[10:11], s[4:5], 0x28                      // 00000000288C: C0060282 00000028
	v_mov_b32_e32 v0, 0                                        // 000000002894: 7E000280
	v_mov_b32_e32 v1, 0                                        // 000000002898: 7E020280
	v_mov_b32_e32 v2, 0                                        // 00000000289C: 7E040280
	s_waitcnt lgkmcnt(0)                                       // 0000000028A0: BF8CC07F
	s_sub_i32 s0, s15, s14                                     // 0000000028A4: 81800E0F
	s_cmp_lt_i32 s0, 4                                         // 0000000028A8: BF048400
	v_mov_b32_e32 v3, 0                                        // 0000000028AC: 7E060280
	s_cbranch_scc1 82                                          // 0000000028B0: BF850052 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0x1fc>
	s_ashr_i32 s1, s14, 31                                     // 0000000028B4: 90019F0E
	s_mov_b32 s0, s14                                          // 0000000028B8: BE80000E
	s_lshl_b64 s[4:5], s[0:1], 2                               // 0000000028BC: 8E848200
	s_sub_i32 s7, 0, s14                                       // 0000000028C0: 81870E80
	v_mov_b32_e32 v0, 0                                        // 0000000028C4: 7E000280
	s_mov_b64 s[20:21], s[16:17]                               // 0000000028C8: BE940110
	s_mov_b64 s[22:23], s[18:19]                               // 0000000028CC: BE960112
	v_mov_b32_e32 v1, 0                                        // 0000000028D0: 7E020280
	v_mov_b32_e32 v2, 0                                        // 0000000028D4: 7E040280
	v_mov_b32_e32 v3, 0                                        // 0000000028D8: 7E060280
	s_add_u32 s0, s20, s4                                      // 0000000028DC: 80000414
	s_addc_u32 s1, s21, s5                                     // 0000000028E0: 82010515
	s_add_u32 s24, s22, s4                                     // 0000000028E4: 80180416
	s_addc_u32 s25, s23, s5                                    // 0000000028E8: 82190517
	s_load_dwordx4 s[24:27], s[24:25], 0x0                     // 0000000028EC: C00A060C 00000000
	v_mov_b32_e32 v12, s8                                      // 0000000028F4: 7E180208
	v_mov_b32_e32 v14, s13                                     // 0000000028F8: 7E1C020D
	s_load_dwordx4 s[0:3], s[0:1], 0x0                         // 0000000028FC: C00A0000 00000000
	s_add_u32 s22, s22, 16                                     // 000000002904: 80169016
	s_waitcnt lgkmcnt(0)                                       // 000000002908: BF8CC07F
	v_mad_i64_i32 v[6:7], s[28:29], s24, v12, v[4:5]           // 00000000290C: D1E91C06 04121818
	v_mad_i64_i32 v[8:9], s[24:25], s25, v12, v[4:5]           // 000000002914: D1E91808 04121819
	v_mad_i64_i32 v[10:11], s[24:25], s26, v12, v[4:5]         // 00000000291C: D1E9180A 0412181A
	v_lshlrev_b64 v[6:7], 2, v[6:7]                            // 000000002924: D28F0006 00020C82
	v_mad_i64_i32 v[12:13], s[24:25], s27, v12, v[4:5]         // 00000000292C: D1E9180C 0412181B
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 000000002934: D28F0008 00021082
	v_add_co_u32_e32 v18, vcc, s12, v6                         // 00000000293C: 32240C0C
	v_addc_co_u32_e32 v19, vcc, v14, v7, vcc                   // 000000002940: 38260F0E
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000002944: D28F000A 00021482
	v_add_co_u32_e32 v20, vcc, s12, v8                         // 00000000294C: 3228100C
	v_addc_co_u32_e32 v21, vcc, v14, v9, vcc                   // 000000002950: 382A130E
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000002954: D28F000C 00021882
	v_add_co_u32_e32 v22, vcc, s12, v10                        // 00000000295C: 322C140C
	v_addc_co_u32_e32 v23, vcc, v14, v11, vcc                  // 000000002960: 382E170E
	v_add_co_u32_e32 v24, vcc, s12, v12                        // 000000002964: 3230180C
	v_addc_co_u32_e32 v25, vcc, v14, v13, vcc                  // 000000002968: 38321B0E
	global_load_dwordx4 v[6:9], v[18:19], off                  // 00000000296C: DC5C8000 067F0012
	global_load_dwordx4 v[10:13], v[20:21], off                // 000000002974: DC5C8000 0A7F0014
	global_load_dwordx4 v[14:17], v[22:23], off                // 00000000297C: DC5C8000 0E7F0016
	s_addc_u32 s23, s23, 0                                     // 000000002984: 82178017
	s_add_i32 s7, s7, -4                                       // 000000002988: 8107C407
	s_waitcnt vmcnt(2)                                         // 00000000298C: BF8C0F72
	v_fmac_f32_e32 v0, s0, v6                                  // 000000002990: 76000C00
	v_fmac_f32_e32 v1, s0, v7                                  // 000000002994: 76020E00
	v_fmac_f32_e32 v2, s0, v8                                  // 000000002998: 76041000
	v_fmac_f32_e32 v3, s0, v9                                  // 00000000299C: 76061200
	global_load_dwordx4 v[6:9], v[24:25], off                  // 0000000029A0: DC5C8000 067F0018
	s_add_i32 s0, s15, s7                                      // 0000000029A8: 8100070F
	s_add_u32 s20, s20, 16                                     // 0000000029AC: 80149014
	s_waitcnt vmcnt(2)                                         // 0000000029B0: BF8C0F72
	v_fmac_f32_e32 v0, s1, v10                                 // 0000000029B4: 76001401
	v_fmac_f32_e32 v1, s1, v11                                 // 0000000029B8: 76021601
	v_fmac_f32_e32 v2, s1, v12                                 // 0000000029BC: 76041801
	v_fmac_f32_e32 v3, s1, v13                                 // 0000000029C0: 76061A01
	s_addc_u32 s21, s21, 0                                     // 0000000029C4: 82158015
	s_waitcnt vmcnt(1)                                         // 0000000029C8: BF8C0F71
	v_fmac_f32_e32 v0, s2, v14                                 // 0000000029CC: 76001C02
	v_fmac_f32_e32 v1, s2, v15                                 // 0000000029D0: 76021E02
	v_fmac_f32_e32 v2, s2, v16                                 // 0000000029D4: 76042002
	v_fmac_f32_e32 v3, s2, v17                                 // 0000000029D8: 76062202
	s_cmp_lt_i32 s0, 4                                         // 0000000029DC: BF048400
	s_waitcnt vmcnt(0)                                         // 0000000029E0: BF8C0F70
	v_fmac_f32_e32 v0, s3, v6                                  // 0000000029E4: 76000C03
	v_fmac_f32_e32 v1, s3, v7                                  // 0000000029E8: 76020E03
	v_fmac_f32_e32 v2, s3, v8                                  // 0000000029EC: 76041003
	v_fmac_f32_e32 v3, s3, v9                                  // 0000000029F0: 76061203
	s_cbranch_scc0 65465                                       // 0000000029F4: BF84FFB9 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0xdc>
	s_sub_i32 s14, 0, s7                                       // 0000000029F8: 818E0780
	s_cmp_ge_i32 s14, s15                                      // 0000000029FC: BF030F0E
	s_cbranch_scc1 34                                          // 000000002A00: BF850022 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0x28c>
	s_ashr_i32 s1, s14, 31                                     // 000000002A04: 90019F0E
	s_mov_b32 s0, s14                                          // 000000002A08: BE80000E
	s_lshl_b64 s[2:3], s[0:1], 2                               // 000000002A0C: 8E828200
	s_add_u32 s0, s18, s2                                      // 000000002A10: 80000212
	s_addc_u32 s1, s19, s3                                     // 000000002A14: 82010313
	s_add_u32 s2, s16, s2                                      // 000000002A18: 80020210
	s_addc_u32 s3, s17, s3                                     // 000000002A1C: 82030311
	s_load_dword s4, s[0:1], 0x0                               // 000000002A20: C0020100 00000000
	v_mov_b32_e32 v6, s8                                       // 000000002A28: 7E0C0208
	v_mov_b32_e32 v8, s13                                      // 000000002A2C: 7E10020D
	s_add_i32 s14, s14, 1                                      // 000000002A30: 810E810E
	s_add_u32 s0, s0, 4                                        // 000000002A34: 80008400
	s_waitcnt lgkmcnt(0)                                       // 000000002A38: BF8CC07F
	v_mad_i64_i32 v[6:7], s[4:5], s4, v6, v[4:5]               // 000000002A3C: D1E90406 04120C04
	s_load_dword s4, s[2:3], 0x0                               // 000000002A44: C0020101 00000000
	s_addc_u32 s1, s1, 0                                       // 000000002A4C: 82018001
	v_lshlrev_b64 v[6:7], 2, v[6:7]                            // 000000002A50: D28F0006 00020C82
	s_add_u32 s2, s2, 4                                        // 000000002A58: 80028402
	v_add_co_u32_e32 v6, vcc, s12, v6                          // 000000002A5C: 320C0C0C
	v_addc_co_u32_e32 v7, vcc, v8, v7, vcc                     // 000000002A60: 380E0F08
	global_load_dwordx4 v[6:9], v[6:7], off                    // 000000002A64: DC5C8000 067F0006
	s_addc_u32 s3, s3, 0                                       // 000000002A6C: 82038003
	s_cmp_lt_i32 s14, s15                                      // 000000002A70: BF040F0E
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000002A74: BF8C0070
	v_fmac_f32_e32 v0, s4, v6                                  // 000000002A78: 76000C04
	v_fmac_f32_e32 v1, s4, v7                                  // 000000002A7C: 76020E04
	v_fmac_f32_e32 v2, s4, v8                                  // 000000002A80: 76041004
	v_fmac_f32_e32 v3, s4, v9                                  // 000000002A84: 76061204
	s_cbranch_scc1 65509                                       // 000000002A88: BF85FFE5 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0x220>
	s_mul_hi_i32 s1, s6, s8                                    // 000000002A8C: 96810806
	s_mul_i32 s0, s6, s8                                       // 000000002A90: 92000806
	s_lshl_b64 s[0:1], s[0:1], 2                               // 000000002A94: 8E808200
	s_add_u32 s0, s10, s0                                      // 000000002A98: 8000000A
	v_lshlrev_b64 v[4:5], 2, v[4:5]                            // 000000002A9C: D28F0004 00020882
	s_addc_u32 s1, s11, s1                                     // 000000002AA4: 8201010B
	v_mov_b32_e32 v6, s1                                       // 000000002AA8: 7E0C0201
	v_add_co_u32_e32 v4, vcc, s0, v4                           // 000000002AAC: 32080800
	v_addc_co_u32_e32 v5, vcc, v6, v5, vcc                     // 000000002AB0: 380A0B06
	global_store_dwordx4 v[4:5], v[0:3], off                   // 000000002AB4: DC7C8000 007F0004
	s_endpgm                                                   // 000000002ABC: BF810000
		...

0000000000002b00 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf>:
	s_load_dwordx2 s[0:1], s[4:5], 0x0                         // 000000002B00: C0060002 00000000
	v_lshl_add_u32 v1, s6, 2, v1                               // 000000002B08: D1FD0001 04050406
	v_readfirstlane_b32 s2, v1                                 // 000000002B10: 7E040501
	s_waitcnt lgkmcnt(0)                                       // 000000002B14: BF8CC07F
	s_cmp_ge_u32 s2, s0                                        // 000000002B18: BF090002
	s_cbranch_scc1 176                                         // 000000002B1C: BF8500B0 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x2e0>
	s_mov_b32 s8, s7                                           // 000000002B20: BE880007
	s_mov_b32 s9, 0                                            // 000000002B24: BE890080
	s_lshl_b64 s[6:7], s[8:9], 9                               // 000000002B28: 8E868908
	v_lshlrev_b32_e32 v0, 2, v0                                // 000000002B2C: 24000082
	v_mov_b32_e32 v1, s7                                       // 000000002B30: 7E020207
	v_add_co_u32_e32 v12, vcc, s6, v0                          // 000000002B34: 32180006
	v_addc_co_u32_e32 v13, vcc, 0, v1, vcc                     // 000000002B38: 381A0280
	s_ashr_i32 s7, s1, 31                                      // 000000002B3C: 90079F01
	s_mov_b32 s6, s1                                           // 000000002B40: BE860001
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 000000002B44: 7DD81806
	s_and_saveexec_b64 s[0:1], vcc                             // 000000002B48: BE80206A
	s_cbranch_execz 164                                        // 000000002B4C: BF8800A4 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x2e0>
	s_load_dwordx2 s[0:1], s[4:5], 0x8                         // 000000002B50: C0060002 00000008
	s_load_dwordx2 s[8:9], s[4:5], 0x28                        // 000000002B58: C0060202 00000028
	s_ashr_i32 s3, s2, 31                                      // 000000002B60: 90039F02
	s_lshl_b64 s[10:11], s[2:3], 2                             // 000000002B64: 8E8A8202
	v_add_co_u32_e32 v0, vcc, 0x100, v12                       // 000000002B68: 320018FF 00000100
	s_waitcnt lgkmcnt(0)                                       // 000000002B70: BF8CC07F
	s_add_u32 s0, s0, s10                                      // 000000002B74: 80000A00
	s_addc_u32 s1, s1, s11                                     // 000000002B78: 82010B01
	s_load_dwordx2 s[14:15], s[0:1], 0x0                       // 000000002B7C: C0060380 00000000
	v_addc_co_u32_e32 v1, vcc, 0, v13, vcc                     // 000000002B84: 38021A80
	v_cmp_gt_u64_e64 s[0:1], s[6:7], v[0:1]                    // 000000002B88: D0EC0000 00020006
	v_mov_b32_e32 v4, 0                                        // 000000002B90: 7E080280
	s_waitcnt lgkmcnt(0)                                       // 000000002B94: BF8CC07F
	s_cmp_ge_i32 s14, s15                                      // 000000002B98: BF030F0E
	v_mov_b32_e32 v5, 0                                        // 000000002B9C: 7E0A0280
	v_mov_b32_e32 v6, 0                                        // 000000002BA0: 7E0C0280
	v_mov_b32_e32 v7, 0                                        // 000000002BA4: 7E0E0280
	v_mov_b32_e32 v0, 0                                        // 000000002BA8: 7E000280
	v_mov_b32_e32 v1, 0                                        // 000000002BAC: 7E020280
	v_mov_b32_e32 v2, 0                                        // 000000002BB0: 7E040280
	v_mov_b32_e32 v3, 0                                        // 000000002BB4: 7E060280
	s_cbranch_scc1 121                                         // 000000002BB8: BF850079 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x2a0>
	s_load_dwordx2 s[12:13], s[4:5], 0x10                      // 000000002BBC: C0060302 00000010
	s_load_dwordx2 s[16:17], s[4:5], 0x18                      // 000000002BC4: C0060402 00000018
	s_load_dwordx2 s[10:11], s[4:5], 0x20                      // 000000002BCC: C0060282 00000020
	s_ashr_i32 s5, s14, 31                                     // 000000002BD4: 90059F0E
	s_mov_b32 s4, s14                                          // 000000002BD8: BE84000E
	s_lshl_b64 s[4:5], s[4:5], 2                               // 000000002BDC: 8E848204
	s_waitcnt lgkmcnt(0)                                       // 000000002BE0: BF8CC07F
	s_add_u32 s18, s16, s4                                     // 000000002BE4: 80120410
	s_addc_u32 s19, s17, s5                                    // 000000002BE8: 82130511
	s_add_u32 s20, s12, s4                                     // 000000002BEC: 8014040C
	s_addc_u32 s21, s13, s5                                    // 000000002BF0: 8215050D
	s_add_u32 s3, s4, 4                                        // 000000002BF4: 80038404
	s_load_dword s19, s[18:19], 0x0                            // 000000002BF8: C00204C9 00000000
	s_addc_u32 s7, s5, 0                                       // 000000002C00: 82078005
	s_load_dword s18, s[20:21], 0x0                            // 000000002C04: C002048A 00000000
	s_add_u32 s4, s12, s3                                      // 000000002C0C: 8004030C
	s_addc_u32 s5, s13, s7                                     // 000000002C10: 8205070D
	s_add_u32 s12, s16, s3                                     // 000000002C14: 800C0310
	v_lshlrev_b64 v[14:15], 2, v[12:13]                        // 000000002C18: D28F000E 00021882
	s_addc_u32 s13, s17, s7                                    // 000000002C20: 820D0711
	s_sub_i32 s7, s15, s14                                     // 000000002C24: 81870E0F
	v_mov_b32_e32 v18, 0                                       // 000000002C28: 7E240280
	v_mov_b32_e32 v19, 0                                       // 000000002C2C: 7E260280
	v_mov_b32_e32 v20, 0                                       // 000000002C30: 7E280280
	v_mov_b32_e32 v21, 0                                       // 000000002C34: 7E2A0280
	v_mov_b32_e32 v8, 0                                        // 000000002C38: 7E100280
	v_mov_b32_e32 v9, 0                                        // 000000002C3C: 7E120280
	v_mov_b32_e32 v16, 0                                       // 000000002C40: 7E200280
	v_mov_b32_e32 v17, 0                                       // 000000002C44: 7E220280
	s_branch 19                                                // 000000002C48: BF820013 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x198>
	s_or_b64 exec, exec, s[16:17]                              // 000000002C4C: 87FE107E
	s_load_dword s19, s[12:13], 0x0                            // 000000002C50: C00204C6 00000000
	s_load_dword s18, s[4:5], 0x0                              // 000000002C58: C0020482 00000000
	s_add_u32 s4, s4, 4                                        // 000000002C60: 80048404
	s_addc_u32 s5, s5, 0                                       // 000000002C64: 82058005
	s_add_u32 s12, s12, 4                                      // 000000002C68: 800C840C
	s_waitcnt vmcnt(0)                                         // 000000002C6C: BF8C0F70
	v_fma_f32 v17, s3, v8, v4                                  // 000000002C70: D1CB0011 04121003
	v_fma_f32 v16, s3, v9, v5                                  // 000000002C78: D1CB0010 04161203
	v_fma_f32 v9, s3, v10, v6                                  // 000000002C80: D1CB0009 041A1403
	v_fma_f32 v8, s3, v11, v7                                  // 000000002C88: D1CB0008 041E1603
	s_addc_u32 s13, s13, 0                                     // 000000002C90: 820D800D
	s_add_i32 s7, s7, -1                                       // 000000002C94: 8107C107
	v_mov_b32_e32 v4, v17                                      // 000000002C98: 7E080311
	v_mov_b32_e32 v5, v16                                      // 000000002C9C: 7E0A0310
	v_mov_b32_e32 v6, v9                                       // 000000002CA0: 7E0C0309
	v_mov_b32_e32 v7, v8                                       // 000000002CA4: 7E0E0308
	v_mov_b32_e32 v0, v21                                      // 000000002CA8: 7E000315
	v_mov_b32_e32 v1, v20                                      // 000000002CAC: 7E020314
	v_mov_b32_e32 v2, v19                                      // 000000002CB0: 7E040313
	v_mov_b32_e32 v3, v18                                      // 000000002CB4: 7E060312
	s_waitcnt lgkmcnt(0)                                       // 000000002CB8: BF8CC07F
	s_mov_b32 s3, s19                                          // 000000002CBC: BE830013
	s_mul_hi_i32 s15, s18, s6                                  // 000000002CC0: 968F0612
	s_cmp_lt_i32 s7, 2                                         // 000000002CC4: BF048207
	s_mul_i32 s14, s18, s6                                     // 000000002CC8: 920E0612
	s_cbranch_scc1 26                                          // 000000002CCC: BF85001A <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x238>
	s_lshl_b64 s[16:17], s[14:15], 2                           // 000000002CD0: 8E90820E
	s_add_u32 s16, s10, s16                                    // 000000002CD4: 8010100A
	s_addc_u32 s17, s11, s17                                   // 000000002CD8: 8211110B
	v_mov_b32_e32 v8, s17                                      // 000000002CDC: 7E100211
	v_add_co_u32_e32 v16, vcc, s16, v14                        // 000000002CE0: 32201C10
	v_addc_co_u32_e32 v17, vcc, v8, v15, vcc                   // 000000002CE4: 38221F08
	global_load_dwordx4 v[8:11], v[16:17], off                 // 000000002CE8: DC5C8000 087F0010
	v_mov_b32_e32 v18, v3                                      // 000000002CF0: 7E240303
	v_mov_b32_e32 v19, v2                                      // 000000002CF4: 7E260302
	v_mov_b32_e32 v20, v1                                      // 000000002CF8: 7E280301
	v_mov_b32_e32 v21, v0                                      // 000000002CFC: 7E2A0300
	s_and_saveexec_b64 s[16:17], s[0:1]                        // 000000002D00: BE902000
	s_cbranch_execz 65489                                      // 000000002D04: BF88FFD1 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x14c>
	global_load_dwordx4 v[21:24], v[16:17], off offset:1024    // 000000002D08: DC5C8400 157F0010
	s_waitcnt vmcnt(0)                                         // 000000002D10: BF8C0F70
	v_fma_f32 v21, s3, v21, v0                                 // 000000002D14: D1CB0015 04022A03
	v_fma_f32 v20, s3, v22, v1                                 // 000000002D1C: D1CB0014 04062C03
	v_fma_f32 v19, s3, v23, v2                                 // 000000002D24: D1CB0013 040A2E03
	v_fma_f32 v18, s3, v24, v3                                 // 000000002D2C: D1CB0012 040E3003
	s_branch 65477                                             // 000000002D34: BF82FFC5 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x14c>
	s_cbranch_execz 65495                                      // 000000002D38: BF88FFD7 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x198>
	s_lshl_b64 s[4:5], s[14:15], 2                             // 000000002D3C: 8E84820E
	s_add_u32 s4, s10, s4                                      // 000000002D40: 8004040A
	v_lshlrev_b64 v[8:9], 2, v[12:13]                          // 000000002D44: D28F0008 00021882
	s_addc_u32 s5, s11, s5                                     // 000000002D4C: 8205050B
	v_mov_b32_e32 v10, s5                                      // 000000002D50: 7E140205
	v_add_co_u32_e32 v14, vcc, s4, v8                          // 000000002D54: 321C1004
	v_addc_co_u32_e32 v15, vcc, v10, v9, vcc                   // 000000002D58: 381E130A
	global_load_dwordx4 v[8:11], v[14:15], off                 // 000000002D5C: DC5C8000 087F000E
	s_and_saveexec_b64 s[4:5], s[0:1]                          // 000000002D64: BE842000
	s_cbranch_execz 7                                          // 000000002D68: BF880007 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x288>
	global_load_dwordx4 v[14:17], v[14:15], off offset:1024    // 000000002D6C: DC5C8400 0E7F000E
	s_waitcnt vmcnt(0)                                         // 000000002D74: BF8C0F70
	v_fmac_f32_e32 v0, s3, v14                                 // 000000002D78: 76001C03
	v_fmac_f32_e32 v1, s3, v15                                 // 000000002D7C: 76021E03
	v_fmac_f32_e32 v2, s3, v16                                 // 000000002D80: 76042003
	v_fmac_f32_e32 v3, s3, v17                                 // 000000002D84: 76062203
	s_or_b64 exec, exec, s[4:5]                                // 000000002D88: 87FE047E
	s_waitcnt vmcnt(0)                                         // 000000002D8C: BF8C0F70
	v_fmac_f32_e32 v4, s3, v8                                  // 000000002D90: 76081003
	v_fmac_f32_e32 v5, s3, v9                                  // 000000002D94: 760A1203
	v_fmac_f32_e32 v6, s3, v10                                 // 000000002D98: 760C1403
	v_fmac_f32_e32 v7, s3, v11                                 // 000000002D9C: 760E1603
	s_mul_hi_i32 s3, s2, s6                                    // 000000002DA0: 96830602
	s_mul_i32 s2, s2, s6                                       // 000000002DA4: 92020602
	s_lshl_b64 s[2:3], s[2:3], 2                               // 000000002DA8: 8E828202
	s_add_u32 s2, s8, s2                                       // 000000002DAC: 80020208
	v_lshlrev_b64 v[8:9], 2, v[12:13]                          // 000000002DB0: D28F0008 00021882
	s_addc_u32 s3, s9, s3                                      // 000000002DB8: 82030309
	v_mov_b32_e32 v10, s3                                      // 000000002DBC: 7E140203
	v_add_co_u32_e32 v8, vcc, s2, v8                           // 000000002DC0: 32101002
	v_addc_co_u32_e32 v9, vcc, v10, v9, vcc                    // 000000002DC4: 3812130A
	global_store_dwordx4 v[8:9], v[4:7], off                   // 000000002DC8: DC7C8000 007F0408
	s_and_b64 exec, exec, s[0:1]                               // 000000002DD0: 86FE007E
	s_cbranch_execz 2                                          // 000000002DD4: BF880002 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x2e0>
	global_store_dwordx4 v[8:9], v[0:3], off offset:1024       // 000000002DD8: DC7C8400 007F0008
	s_endpgm                                                   // 000000002DE0: BF810000
		...

0000000000002e00 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf>:
	s_mov_b32 s9, 0                                            // 000000002E00: BE890080
	s_mov_b32 s8, s7                                           // 000000002E04: BE880007
	s_mov_b32 s7, s9                                           // 000000002E08: BE870009
	s_lshl_b64 s[34:35], s[6:7], 3                             // 000000002E0C: 8EA28306
	v_mov_b32_e32 v2, s35                                      // 000000002E10: 7E040223
	v_add_co_u32_e32 v4, vcc, s34, v1                          // 000000002E14: 32080222
	s_load_dwordx2 s[22:23], s[4:5], 0x0                       // 000000002E18: C0060582 00000000
	s_load_dwordx2 s[2:3], s[4:5], 0x8                         // 000000002E20: C0060082 00000008
	s_load_dwordx2 s[24:25], s[4:5], 0x10                      // 000000002E28: C0060602 00000010
	s_load_dwordx2 s[26:27], s[4:5], 0x18                      // 000000002E30: C0060682 00000018
	s_load_dwordx2 s[28:29], s[4:5], 0x20                      // 000000002E38: C0060702 00000020
	s_load_dwordx2 s[20:21], s[4:5], 0x28                      // 000000002E40: C0060502 00000028
	v_addc_co_u32_e32 v5, vcc, 0, v2, vcc                      // 000000002E48: 380A0480
	s_waitcnt lgkmcnt(0)                                       // 000000002E4C: BF8CC07F
	s_ashr_i32 s5, s22, 31                                     // 000000002E50: 90059F16
	s_mov_b32 s4, s22                                          // 000000002E54: BE840016
	v_cmp_gt_u64_e64 s[0:1], s[4:5], v[4:5]                    // 000000002E58: D0EC0000 00020804
	v_mov_b32_e32 v6, 0                                        // 000000002E60: 7E0C0280
	v_mov_b32_e32 v7, 0                                        // 000000002E64: 7E0E0280
	s_and_saveexec_b64 s[6:7], s[0:1]                          // 000000002E68: BE862000
	s_cbranch_execz 7                                          // 000000002E6C: BF880007 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x8c>
	v_lshlrev_b64 v[2:3], 2, v[4:5]                            // 000000002E70: D28F0002 00020882
	v_mov_b32_e32 v6, s3                                       // 000000002E78: 7E0C0203
	v_add_co_u32_e32 v2, vcc, s2, v2                           // 000000002E7C: 32040402
	v_addc_co_u32_e32 v3, vcc, v6, v3, vcc                     // 000000002E80: 38060706
	global_load_dwordx2 v[6:7], v[2:3], off                    // 000000002E84: DC548000 067F0002
	s_or_b64 exec, exec, s[6:7]                                // 000000002E8C: 87FE067E
	s_lshl_b64 s[6:7], s[8:9], 8                               // 000000002E90: 8E868808
	s_add_u32 s8, s34, 8                                       // 000000002E94: 80088822
	v_mov_b32_e32 v2, s4                                       // 000000002E98: 7E040204
	s_addc_u32 s9, s35, 0                                      // 000000002E9C: 82098023
	v_mov_b32_e32 v3, s5                                       // 000000002EA0: 7E060205
	v_cmp_lt_u64_e32 vcc, s[8:9], v[2:3]                       // 000000002EA4: 7DD20408
	v_or_b32_e32 v2, s6, v0                                    // 000000002EA8: 28040006
	s_and_b64 s[10:11], vcc, exec                              // 000000002EAC: 868A7E6A
	s_cselect_b32 s5, s9, s5                                   // 000000002EB0: 85050509
	s_cselect_b32 s4, s8, s4                                   // 000000002EB4: 85040408
	s_lshl_b64 s[4:5], s[4:5], 2                               // 000000002EB8: 8E848204
	s_add_u32 s4, s2, s4                                       // 000000002EBC: 80040402
	s_addc_u32 s5, s3, s5                                      // 000000002EC0: 82050503
	s_lshl_b64 s[8:9], s[34:35], 2                             // 000000002EC4: 8E888222
	s_add_u32 s36, s2, s8                                      // 000000002EC8: 80240802
	s_addc_u32 s37, s3, s9                                     // 000000002ECC: 82250903
	s_load_dword s2, s[4:5], 0x0                               // 000000002ED0: C0020082 00000000
	s_load_dword s3, s[36:37], 0x0                             // 000000002ED8: C00200D2 00000000
	v_mov_b32_e32 v3, s7                                       // 000000002EE0: 7E060207
	s_waitcnt lgkmcnt(0)                                       // 000000002EE4: BF8CC07F
	s_sub_i32 s2, s2, s3                                       // 000000002EE8: 81820302
	s_cmpk_gt_i32 s2, 0x3ff                                    // 000000002EEC: B20203FF
	s_cbranch_scc0 374                                         // 000000002EF0: BF840176 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x6cc>
	v_cmp_eq_u32_e32 vcc, 0, v0                                // 000000002EF4: 7D940080
	s_and_saveexec_b64 s[2:3], vcc                             // 000000002EF8: BE82206A
	s_cbranch_execz 5                                          // 000000002EFC: BF880005 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x114>
	s_waitcnt vmcnt(0)                                         // 000000002F00: BF8C0F70
	v_sub_u32_e32 v8, v7, v6                                   // 000000002F04: 6A100D07
	v_lshlrev_b32_e32 v9, 2, v1                                // 000000002F08: 24120282
	ds_write_b32 v9, v8 offset:18432                           // 000000002F0C: D81A4800 00000809
	s_or_b64 exec, exec, s[2:3]                                // 000000002F14: 87FE027E
	s_movk_i32 s2, 0x4800                                      // 000000002F18: B0024800
	v_add_u32_e64 v8, s2, 0                                    // 000000002F1C: D1340008 00010002
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000002F24: BF8C0070
	s_barrier                                                  // 000000002F28: BF8A0000
	s_waitcnt lgkmcnt(0)                                       // 000000002F2C: BF8CC07F
	ds_read2_b64 v[10:13], v8 offset1:1                        // 000000002F30: D8EE0100 0A000008
	ds_read2_b64 v[14:17], v8 offset0:2 offset1:3              // 000000002F38: D8EE0302 0E000008
	v_mov_b32_e32 v9, 0                                        // 000000002F40: 7E120280
	s_waitcnt lgkmcnt(1)                                       // 000000002F44: BF8CC17F
	v_readfirstlane_b32 s4, v10                                // 000000002F48: 7E08050A
	v_readfirstlane_b32 s2, v11                                // 000000002F4C: 7E04050B
	s_max_i32 s5, s2, 0                                        // 000000002F50: 84058002
	s_max_i32 s6, s2, s4                                       // 000000002F54: 84060402
	s_cmp_gt_i32 s2, s4                                        // 000000002F58: BF020402
	s_cselect_b64 s[18:19], -1, 0                              // 000000002F5C: 859280C1
	s_and_b64 s[2:3], s[18:19], exec                           // 000000002F60: 86827E12
	s_cselect_b32 s2, s4, s5                                   // 000000002F64: 85020504
	v_readfirstlane_b32 s3, v12                                // 000000002F68: 7E06050C
	s_max_i32 s8, s3, s2                                       // 000000002F6C: 84080203
	s_max_i32 s9, s3, s6                                       // 000000002F70: 84090603
	s_cmp_gt_i32 s3, s6                                        // 000000002F74: BF020603
	s_cselect_b64 s[38:39], -1, 0                              // 000000002F78: 85A680C1
	s_and_b64 s[2:3], s[38:39], exec                           // 000000002F7C: 86827E26
	v_readfirstlane_b32 s7, v13                                // 000000002F80: 7E0E050D
	s_cselect_b32 s2, s6, s8                                   // 000000002F84: 85020806
	s_max_i32 s6, s7, s2                                       // 000000002F88: 84060207
	s_max_i32 s8, s7, s9                                       // 000000002F8C: 84080907
	s_cmp_gt_i32 s7, s9                                        // 000000002F90: BF020907
	s_cselect_b64 s[40:41], -1, 0                              // 000000002F94: 85A880C1
	s_and_b64 s[2:3], s[40:41], exec                           // 000000002F98: 86827E28
	s_waitcnt lgkmcnt(0)                                       // 000000002F9C: BF8CC07F
	v_readfirstlane_b32 s5, v14                                // 000000002FA0: 7E0A050E
	s_cselect_b32 s2, s9, s6                                   // 000000002FA4: 85020609
	s_max_i32 s6, s5, s2                                       // 000000002FA8: 84060205
	s_max_i32 s7, s5, s8                                       // 000000002FAC: 84070805
	s_cmp_gt_i32 s5, s8                                        // 000000002FB0: BF020805
	s_cselect_b64 s[42:43], -1, 0                              // 000000002FB4: 85AA80C1
	s_and_b64 s[2:3], s[42:43], exec                           // 000000002FB8: 86827E2A
	v_readfirstlane_b32 s4, v15                                // 000000002FBC: 7E08050F
	s_cselect_b32 s2, s8, s6                                   // 000000002FC0: 85020608
	s_max_i32 s5, s4, s2                                       // 000000002FC4: 84050204
	s_max_i32 s6, s4, s7                                       // 000000002FC8: 84060704
	s_cmp_gt_i32 s4, s7                                        // 000000002FCC: BF020704
	s_cselect_b64 s[44:45], -1, 0                              // 000000002FD0: 85AC80C1
	s_and_b64 s[2:3], s[44:45], exec                           // 000000002FD4: 86827E2C
	s_cselect_b32 s2, s7, s5                                   // 000000002FD8: 85020507
	v_readfirstlane_b32 s3, v16                                // 000000002FDC: 7E060510
	s_max_i32 s5, s3, s2                                       // 000000002FE0: 84050203
	s_max_i32 s7, s3, s6                                       // 000000002FE4: 84070603
	s_cmp_gt_i32 s3, s6                                        // 000000002FE8: BF020603
	s_cselect_b64 s[46:47], -1, 0                              // 000000002FEC: 85AE80C1
	s_and_b64 s[2:3], s[46:47], exec                           // 000000002FF0: 86827E2E
	v_readfirstlane_b32 s4, v17                                // 000000002FF4: 7E080511
	s_cselect_b32 s2, s6, s5                                   // 000000002FF8: 85020506
	s_max_i32 s5, s4, s2                                       // 000000002FFC: 84050204
	s_max_i32 s22, s4, s7                                      // 000000003000: 84160704
	s_cmp_gt_i32 s4, s7                                        // 000000003004: BF020704
	s_cselect_b64 s[48:49], -1, 0                              // 000000003008: 85B080C1
	s_and_b64 s[2:3], s[48:49], exec                           // 00000000300C: 86827E30
	s_cselect_b32 s2, s7, s5                                   // 000000003010: 85020507
	s_cmpk_gt_i32 s22, 0x3ff                                   // 000000003014: B21603FF
	s_cselect_b64 s[4:5], -1, 0                                // 000000003018: 858480C1
	s_ashr_i32 s3, s2, 31                                      // 00000000301C: 90039F02
	v_mov_b32_e32 v8, s22                                      // 000000003020: 7E100216
	s_lshl_b64 s[2:3], s[2:3], 2                               // 000000003024: 8E828202
	v_cmp_le_i64_e32 vcc, s[2:3], v[8:9]                       // 000000003028: 7DC61002
	s_and_b64 s[2:3], s[4:5], vcc                              // 00000000302C: 86826A04
	s_and_b64 vcc, exec, s[2:3]                                // 000000003030: 86EA027E
	s_cbranch_vccnz 296                                        // 000000003034: BF870128 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x6d8>
	v_cmp_gt_i32_e32 vcc, v7, v6                               // 000000003038: 7D880D07
	v_mov_b32_e32 v8, 0                                        // 00000000303C: 7E100280
	v_mov_b32_e32 v14, 0                                       // 000000003040: 7E1C0280
	v_mov_b32_e32 v15, 0                                       // 000000003044: 7E1E0280
	v_mov_b32_e32 v16, 0                                       // 000000003048: 7E200280
	v_mov_b32_e32 v17, 0                                       // 00000000304C: 7E220280
	v_mov_b32_e32 v18, 0                                       // 000000003050: 7E240280
	v_mov_b32_e32 v19, 0                                       // 000000003054: 7E260280
	s_and_saveexec_b64 s[30:31], vcc                           // 000000003058: BE9E206A
	s_cbranch_execz 290                                        // 00000000305C: BF880122 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x6e8>
	v_add_co_u32_e32 v8, vcc, 32, v2                           // 000000003060: 321004A0
	s_ashr_i32 s51, s23, 31                                    // 000000003064: 90339F17
	s_mov_b32 s50, s23                                         // 000000003068: BEB20017
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 00000000306C: 38120680
	v_cmp_gt_u64_e64 s[4:5], s[50:51], v[8:9]                  // 000000003070: D0EC0004 00021032
	v_add_co_u32_e32 v8, vcc, 64, v2                           // 000000003078: 321004C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 00000000307C: 38120680
	v_cmp_gt_u64_e64 s[6:7], s[50:51], v[8:9]                  // 000000003080: D0EC0006 00021032
	v_add_co_u32_e32 v8, vcc, 0x60, v2                         // 000000003088: 321004FF 00000060
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000003090: 38120680
	v_cmp_gt_u64_e64 s[8:9], s[50:51], v[8:9]                  // 000000003094: D0EC0008 00021032
	v_add_co_u32_e32 v8, vcc, 0x80, v2                         // 00000000309C: 321004FF 00000080
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000030A4: 38120680
	v_cmp_gt_u64_e64 s[10:11], s[50:51], v[8:9]                // 0000000030A8: D0EC000A 00021032
	v_add_co_u32_e32 v8, vcc, 0xa0, v2                         // 0000000030B0: 321004FF 000000A0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000030B8: 38120680
	v_cmp_gt_u64_e64 s[12:13], s[50:51], v[8:9]                // 0000000030BC: D0EC000C 00021032
	v_add_co_u32_e32 v8, vcc, 0xc0, v2                         // 0000000030C4: 321004FF 000000C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000030CC: 38120680
	v_cmp_gt_u64_e64 s[14:15], s[50:51], v[8:9]                // 0000000030D0: D0EC000E 00021032
	v_add_co_u32_e32 v8, vcc, 0xe0, v2                         // 0000000030D8: 321004FF 000000E0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000030E0: 38120680
	v_cmp_gt_u64_e64 s[2:3], s[50:51], v[2:3]                  // 0000000030E4: D0EC0002 00020432
	v_cmp_gt_u64_e32 vcc, s[50:51], v[8:9]                     // 0000000030EC: 7DD81032
	s_mov_b64 s[52:53], 0                                      // 0000000030F0: BEB40180
	v_mov_b32_e32 v19, 0                                       // 0000000030F4: 7E260280
	v_mov_b32_e32 v18, 0                                       // 0000000030F8: 7E240280
	v_mov_b32_e32 v17, 0                                       // 0000000030FC: 7E220280
	v_mov_b32_e32 v16, 0                                       // 000000003100: 7E200280
	v_mov_b32_e32 v15, 0                                       // 000000003104: 7E1E0280
	v_mov_b32_e32 v14, 0                                       // 000000003108: 7E1C0280
	v_mov_b32_e32 v8, 0                                        // 00000000310C: 7E100280
	v_mov_b32_e32 v9, 0                                        // 000000003110: 7E120280
	v_mov_b32_e32 v12, v6                                      // 000000003114: 7E180306
	s_branch 8                                                 // 000000003118: BF820008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x33c>
	s_or_b64 exec, exec, s[56:57]                              // 00000000311C: 87FE387E
	s_or_b64 exec, exec, s[54:55]                              // 000000003120: 87FE367E
	v_add_u32_e32 v12, v13, v12                                // 000000003124: 6818190D
	v_cmp_ge_i32_e64 s[16:17], v12, v7                         // 000000003128: D0C60010 00020F0C
	s_or_b64 s[52:53], s[16:17], s[52:53]                      // 000000003130: 87B43410
	s_andn2_b64 exec, exec, s[52:53]                           // 000000003134: 89FE347E
	s_cbranch_execz 234                                        // 000000003138: BF8800EA <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x6e4>
	v_sub_u32_e32 v10, v7, v12                                 // 00000000313C: 6A141907
	v_min_i32_e32 v13, 32, v10                                 // 000000003140: 181A14A0
	v_cmp_lt_i32_e64 s[16:17], v0, v13                         // 000000003144: D0C10010 00021B00
	s_waitcnt vmcnt(1)                                         // 00000000314C: BF8C0F71
	v_mov_b32_e32 v20, 0                                       // 000000003150: 7E280280
	s_waitcnt vmcnt(0)                                         // 000000003154: BF8C0F70
	v_mov_b32_e32 v21, 0                                       // 000000003158: 7E2A0280
	s_and_saveexec_b64 s[54:55], s[16:17]                      // 00000000315C: BEB62010
	s_cbranch_execz 20                                         // 000000003160: BF880014 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x3b4>
	v_add_u32_e32 v20, v12, v0                                 // 000000003164: 6828010C
	v_ashrrev_i32_e32 v21, 31, v20                             // 000000003168: 222A289F
	v_lshlrev_b64 v[21:22], 2, v[20:21]                        // 00000000316C: D28F0015 00022882
	v_mov_b32_e32 v11, s25                                     // 000000003174: 7E160219
	v_add_co_u32_e64 v23, s[16:17], s24, v21                   // 000000003178: D1191017 00022A18
	s_waitcnt lgkmcnt(0)                                       // 000000003180: BF8CC07F
	v_addc_co_u32_e64 v24, s[16:17], v11, v22, s[16:17]        // 000000003184: D11C1018 00422D0B
	v_mov_b32_e32 v11, s27                                     // 00000000318C: 7E16021B
	v_add_co_u32_e64 v21, s[16:17], s26, v21                   // 000000003190: D1191015 00022A1A
	v_addc_co_u32_e64 v22, s[16:17], v11, v22, s[16:17]        // 000000003198: D11C1016 00422D0B
	global_load_dword v20, v[23:24], off                       // 0000000031A0: DC508000 147F0017
	s_nop 0                                                    // 0000000031A8: BF800000
	global_load_dword v21, v[21:22], off                       // 0000000031AC: DC508000 157F0015
	s_or_b64 exec, exec, s[54:55]                              // 0000000031B4: 87FE367E
	v_cmp_lt_i32_e64 s[16:17], 0, v10                          // 0000000031B8: D0C10010 00021480
	s_and_saveexec_b64 s[54:55], s[16:17]                      // 0000000031C0: BEB62010
	s_cbranch_execz 65494                                      // 0000000031C4: BF88FFD6 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x320>
	v_mbcnt_lo_u32_b32 v10, -1, 0                              // 0000000031C8: D28C000A 000100C1
	v_mbcnt_hi_u32_b32 v10, -1, v10                            // 0000000031D0: D28D000A 000214C1
	s_mov_b32 s33, 0                                           // 0000000031D8: BEA10080
	v_and_b32_e32 v22, 32, v10                                 // 0000000031DC: 262C14A0
	v_max_i32_e32 v23, 1, v13                                  // 0000000031E0: 1A2E1A81
	s_mov_b64 s[56:57], 0                                      // 0000000031E4: BEB80180
	s_branch 7                                                 // 0000000031E8: BF820007 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x408>
	s_or_b64 exec, exec, s[58:59]                              // 0000000031EC: 87FE3A7E
	s_add_i32 s33, s33, 1                                      // 0000000031F0: 81218121
	v_cmp_eq_u32_e64 s[16:17], s33, v23                        // 0000000031F4: D0CA0010 00022E21
	s_or_b64 s[56:57], s[16:17], s[56:57]                      // 0000000031FC: 87B83810
	s_andn2_b64 exec, exec, s[56:57]                           // 000000003200: 89FE387E
	s_cbranch_execz 65477                                      // 000000003204: BF88FFC5 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x31c>
	v_or_b32_e32 v10, s33, v22                                 // 000000003208: 28142C21
	v_lshlrev_b32_e32 v10, 2, v10                              // 00000000320C: 24141482
	s_waitcnt vmcnt(1)                                         // 000000003210: BF8C0F71
	ds_bpermute_b32 v11, v10, v20                              // 000000003214: D87E0000 0B00140A
	s_waitcnt vmcnt(0) lgkmcnt(1)                              // 00000000321C: BF8C0170
	ds_bpermute_b32 v24, v10, v21                              // 000000003220: D87E0000 1800150A
	s_waitcnt lgkmcnt(1)                                       // 000000003228: BF8CC17F
	v_mad_i64_i32 v[10:11], s[16:17], v11, s50, 0              // 00000000322C: D1E9100A 0200650B
	s_and_saveexec_b64 s[58:59], s[2:3]                        // 000000003234: BEBA2002
	s_cbranch_execnz 22                                        // 000000003238: BF890016 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x494>
	s_or_b64 exec, exec, s[58:59]                              // 00000000323C: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[4:5]                        // 000000003240: BEBA2004
	s_cbranch_execnz 37                                        // 000000003244: BF890025 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x4dc>
	s_or_b64 exec, exec, s[58:59]                              // 000000003248: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[6:7]                        // 00000000324C: BEBA2006
	s_cbranch_execnz 52                                        // 000000003250: BF890034 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x524>
	s_or_b64 exec, exec, s[58:59]                              // 000000003254: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[8:9]                        // 000000003258: BEBA2008
	s_cbranch_execnz 67                                        // 00000000325C: BF890043 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x56c>
	s_or_b64 exec, exec, s[58:59]                              // 000000003260: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[10:11]                      // 000000003264: BEBA200A
	s_cbranch_execnz 82                                        // 000000003268: BF890052 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x5b4>
	s_or_b64 exec, exec, s[58:59]                              // 00000000326C: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[12:13]                      // 000000003270: BEBA200C
	s_cbranch_execnz 97                                        // 000000003274: BF890061 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x5fc>
	s_or_b64 exec, exec, s[58:59]                              // 000000003278: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[14:15]                      // 00000000327C: BEBA200E
	s_cbranch_execnz 112                                       // 000000003280: BF890070 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x644>
	s_or_b64 exec, exec, s[58:59]                              // 000000003284: 87FE3A7E
	s_and_saveexec_b64 s[58:59], vcc                           // 000000003288: BEBA206A
	s_cbranch_execz 65495                                      // 00000000328C: BF88FFD7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x3ec>
	s_branch 126                                               // 000000003290: BF82007E <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x68c>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 000000003294: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 00000000329C: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 0000000032A4: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 0000000032AC: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 0000000032B0: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 0000000032B8: D11C101A 0042351B
	global_load_dword v25, v[25:26], off                       // 0000000032C0: DC508000 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000032C8: BF8C0070
	v_fmac_f32_e32 v19, v25, v24                               // 0000000032CC: 76263119
	s_or_b64 exec, exec, s[58:59]                              // 0000000032D0: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[4:5]                        // 0000000032D4: BEBA2004
	s_cbranch_execz 65499                                      // 0000000032D8: BF88FFDB <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x448>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 0000000032DC: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 0000000032E4: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 0000000032EC: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 0000000032F4: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 0000000032F8: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 000000003300: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:128            // 000000003308: DC508080 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003310: BF8C0070
	v_fmac_f32_e32 v18, v25, v24                               // 000000003314: 76243119
	s_or_b64 exec, exec, s[58:59]                              // 000000003318: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[6:7]                        // 00000000331C: BEBA2006
	s_cbranch_execz 65484                                      // 000000003320: BF88FFCC <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x454>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 000000003324: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 00000000332C: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000003334: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 00000000333C: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 000000003340: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 000000003348: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:256            // 000000003350: DC508100 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003358: BF8C0070
	v_fmac_f32_e32 v17, v25, v24                               // 00000000335C: 76223119
	s_or_b64 exec, exec, s[58:59]                              // 000000003360: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[8:9]                        // 000000003364: BEBA2008
	s_cbranch_execz 65469                                      // 000000003368: BF88FFBD <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x460>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 00000000336C: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 000000003374: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 00000000337C: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000003384: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 000000003388: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 000000003390: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:384            // 000000003398: DC508180 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000033A0: BF8C0070
	v_fmac_f32_e32 v16, v25, v24                               // 0000000033A4: 76203119
	s_or_b64 exec, exec, s[58:59]                              // 0000000033A8: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[10:11]                      // 0000000033AC: BEBA200A
	s_cbranch_execz 65454                                      // 0000000033B0: BF88FFAE <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x46c>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 0000000033B4: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 0000000033BC: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 0000000033C4: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 0000000033CC: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 0000000033D0: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 0000000033D8: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:512            // 0000000033E0: DC508200 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000033E8: BF8C0070
	v_fmac_f32_e32 v15, v25, v24                               // 0000000033EC: 761E3119
	s_or_b64 exec, exec, s[58:59]                              // 0000000033F0: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[12:13]                      // 0000000033F4: BEBA200C
	s_cbranch_execz 65439                                      // 0000000033F8: BF88FF9F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x478>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 0000000033FC: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 000000003404: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 00000000340C: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000003414: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 000000003418: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 000000003420: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:640            // 000000003428: DC508280 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003430: BF8C0070
	v_fmac_f32_e32 v14, v25, v24                               // 000000003434: 761C3119
	s_or_b64 exec, exec, s[58:59]                              // 000000003438: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[14:15]                      // 00000000343C: BEBA200E
	s_cbranch_execz 65424                                      // 000000003440: BF88FF90 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x484>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 000000003444: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 00000000344C: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000003454: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 00000000345C: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 000000003460: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 000000003468: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:768            // 000000003470: DC508300 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003478: BF8C0070
	v_fmac_f32_e32 v8, v25, v24                                // 00000000347C: 76103119
	s_or_b64 exec, exec, s[58:59]                              // 000000003480: 87FE3A7E
	s_and_saveexec_b64 s[58:59], vcc                           // 000000003484: BEBA206A
	s_cbranch_execz 65368                                      // 000000003488: BF88FF58 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x3ec>
	v_add_co_u32_e64 v10, s[16:17], v10, v2                    // 00000000348C: D119100A 0002050A
	v_addc_co_u32_e64 v11, s[16:17], v11, v3, s[16:17]         // 000000003494: D11C100B 0042070B
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 00000000349C: D28F000A 00021482
	v_mov_b32_e32 v25, s29                                     // 0000000034A4: 7E32021D
	v_add_co_u32_e64 v10, s[16:17], s28, v10                   // 0000000034A8: D119100A 0002141C
	v_addc_co_u32_e64 v11, s[16:17], v25, v11, s[16:17]        // 0000000034B0: D11C100B 00421719
	global_load_dword v10, v[10:11], off offset:896            // 0000000034B8: DC508380 0A7F000A
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000034C0: BF8C0070
	v_fmac_f32_e32 v9, v10, v24                                // 0000000034C4: 7612310A
	s_branch 65352                                             // 0000000034C8: BF82FF48 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x3ec>
	s_mov_b64 s[30:31], 0                                      // 0000000034CC: BE9E0180
	s_cbranch_execnz 1906                                      // 0000000034D0: BF890772 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x249c>
	s_branch 2335                                              // 0000000034D4: BF82091F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b54>
	s_mov_b64 s[30:31], 0                                      // 0000000034D8: BE9E0180
	s_cbranch_execnz 139                                       // 0000000034DC: BF89008B <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x90c>
	s_branch 1901                                              // 0000000034E0: BF82076D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2498>
	s_or_b64 exec, exec, s[52:53]                              // 0000000034E4: 87FE347E
	s_or_b64 exec, exec, s[30:31]                              // 0000000034E8: 87FE1E7E
	s_mov_b64 s[2:3], 0                                        // 0000000034EC: BE820180
	s_mov_b64 s[30:31], 0                                      // 0000000034F0: BE9E0180
	s_and_saveexec_b64 s[4:5], s[0:1]                          // 0000000034F4: BE842000
	s_cbranch_execz 129                                        // 0000000034F8: BF880081 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x900>
	s_ashr_i32 s7, s23, 31                                     // 0000000034FC: 90079F17
	v_mul_lo_u32 v12, v5, s23                                  // 000000003500: D285000C 00002F05
	v_mul_lo_u32 v13, v4, s7                                   // 000000003508: D285000D 00000F04
	v_mad_u64_u32 v[10:11], s[8:9], v4, s23, 0                 // 000000003510: D1E8080A 02002F04
	s_mov_b32 s6, s23                                          // 000000003518: BE860017
	v_cmp_gt_u64_e32 vcc, s[6:7], v[2:3]                       // 00000000351C: 7DD80406
	v_add3_u32 v11, v11, v13, v12                              // 000000003520: D1FF000B 04321B0B
	s_and_saveexec_b64 s[8:9], vcc                             // 000000003528: BE88206A
	s_cbranch_execz 10                                         // 00000000352C: BF88000A <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x758>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 000000003530: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 000000003534: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000003538: D28F000C 00021882
	s_waitcnt vmcnt(1)                                         // 000000003540: BF8C0F71
	v_mov_b32_e32 v20, s21                                     // 000000003544: 7E280215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000003548: 32181814
	v_addc_co_u32_e32 v13, vcc, v20, v13, vcc                  // 00000000354C: 381A1B14
	global_store_dword v[12:13], v19, off                      // 000000003550: DC708000 007F130C
	s_or_b64 exec, exec, s[8:9]                                // 000000003558: 87FE087E
	v_add_co_u32_e32 v12, vcc, 32, v2                          // 00000000355C: 321804A0
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 000000003560: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 000000003564: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 000000003568: BE88206A
	s_cbranch_execz 9                                          // 00000000356C: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x794>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 000000003570: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 000000003574: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000003578: D28F000C 00021882
	v_mov_b32_e32 v19, s21                                     // 000000003580: 7E260215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000003584: 32181814
	v_addc_co_u32_e32 v13, vcc, v19, v13, vcc                  // 000000003588: 381A1B13
	global_store_dword v[12:13], v18, off offset:128           // 00000000358C: DC708080 007F120C
	s_or_b64 exec, exec, s[8:9]                                // 000000003594: 87FE087E
	v_add_co_u32_e32 v12, vcc, 64, v2                          // 000000003598: 321804C0
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 00000000359C: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 0000000035A0: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 0000000035A4: BE88206A
	s_cbranch_execz 9                                          // 0000000035A8: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x7d0>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 0000000035AC: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 0000000035B0: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 0000000035B4: D28F000C 00021882
	v_mov_b32_e32 v18, s21                                     // 0000000035BC: 7E240215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 0000000035C0: 32181814
	v_addc_co_u32_e32 v13, vcc, v18, v13, vcc                  // 0000000035C4: 381A1B12
	global_store_dword v[12:13], v17, off offset:256           // 0000000035C8: DC708100 007F110C
	s_or_b64 exec, exec, s[8:9]                                // 0000000035D0: 87FE087E
	v_add_co_u32_e32 v12, vcc, 0x60, v2                        // 0000000035D4: 321804FF 00000060
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 0000000035DC: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 0000000035E0: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 0000000035E4: BE88206A
	s_cbranch_execz 9                                          // 0000000035E8: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x810>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 0000000035EC: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 0000000035F0: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 0000000035F4: D28F000C 00021882
	v_mov_b32_e32 v17, s21                                     // 0000000035FC: 7E220215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000003600: 32181814
	v_addc_co_u32_e32 v13, vcc, v17, v13, vcc                  // 000000003604: 381A1B11
	global_store_dword v[12:13], v16, off offset:384           // 000000003608: DC708180 007F100C
	s_or_b64 exec, exec, s[8:9]                                // 000000003610: 87FE087E
	v_add_co_u32_e32 v12, vcc, 0x80, v2                        // 000000003614: 321804FF 00000080
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 00000000361C: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 000000003620: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 000000003624: BE88206A
	s_cbranch_execz 9                                          // 000000003628: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x850>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 00000000362C: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 000000003630: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000003634: D28F000C 00021882
	v_mov_b32_e32 v16, s21                                     // 00000000363C: 7E200215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000003640: 32181814
	v_addc_co_u32_e32 v13, vcc, v16, v13, vcc                  // 000000003644: 381A1B10
	global_store_dword v[12:13], v15, off offset:512           // 000000003648: DC708200 007F0F0C
	s_or_b64 exec, exec, s[8:9]                                // 000000003650: 87FE087E
	v_add_co_u32_e32 v12, vcc, 0xa0, v2                        // 000000003654: 321804FF 000000A0
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 00000000365C: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 000000003660: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 000000003664: BE88206A
	s_cbranch_execz 9                                          // 000000003668: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x890>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 00000000366C: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 000000003670: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000003674: D28F000C 00021882
	v_mov_b32_e32 v15, s21                                     // 00000000367C: 7E1E0215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000003680: 32181814
	v_addc_co_u32_e32 v13, vcc, v15, v13, vcc                  // 000000003684: 381A1B0F
	global_store_dword v[12:13], v14, off offset:640           // 000000003688: DC708280 007F0E0C
	s_or_b64 exec, exec, s[8:9]                                // 000000003690: 87FE087E
	v_add_co_u32_e32 v12, vcc, 0xc0, v2                        // 000000003694: 321804FF 000000C0
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 00000000369C: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 0000000036A0: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 0000000036A4: BE88206A
	s_cbranch_execz 9                                          // 0000000036A8: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x8d0>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 0000000036AC: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 0000000036B0: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 0000000036B4: D28F000C 00021882
	v_mov_b32_e32 v14, s21                                     // 0000000036BC: 7E1C0215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 0000000036C0: 32181814
	v_addc_co_u32_e32 v13, vcc, v14, v13, vcc                  // 0000000036C4: 381A1B0E
	global_store_dword v[12:13], v8, off offset:768            // 0000000036C8: DC708300 007F080C
	s_or_b64 exec, exec, s[8:9]                                // 0000000036D0: 87FE087E
	v_add_co_u32_e32 v14, vcc, 0xe0, v2                        // 0000000036D4: 321C04FF 000000E0
	v_addc_co_u32_e32 v15, vcc, 0, v3, vcc                     // 0000000036DC: 381E0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[14:15]                     // 0000000036E0: 7DD81C06
	s_mov_b64 s[6:7], 0                                        // 0000000036E4: BE860180
	s_and_saveexec_b64 s[8:9], vcc                             // 0000000036E8: BE88206A
	v_add_co_u32_e32 v12, vcc, v10, v14                        // 0000000036EC: 32181D0A
	s_mov_b64 s[6:7], exec                                     // 0000000036F0: BE86017E
	v_addc_co_u32_e32 v13, vcc, v11, v15, vcc                  // 0000000036F4: 381A1F0B
	s_or_b64 exec, exec, s[8:9]                                // 0000000036F8: 87FE087E
	s_and_b64 s[30:31], s[6:7], exec                           // 0000000036FC: 869E7E06
	s_or_b64 exec, exec, s[4:5]                                // 000000003700: 87FE047E
	s_and_b64 vcc, exec, s[2:3]                                // 000000003704: 86EA027E
	s_cbranch_vccz 1763                                        // 000000003708: BF8606E3 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2498>
	v_cndmask_b32_e64 v8, 0, 1, s[18:19]                       // 00000000370C: D1000008 00490280
	s_and_b64 s[2:3], s[38:39], exec                           // 000000003714: 86827E26
	v_readfirstlane_b32 s2, v8                                 // 000000003718: 7E040508
	s_cselect_b32 s4, 2, s2                                    // 00000000371C: 85040282
	s_and_b64 s[2:3], s[40:41], exec                           // 000000003720: 86827E28
	s_cselect_b32 s4, 3, s4                                    // 000000003724: 85040483
	s_and_b64 s[2:3], s[42:43], exec                           // 000000003728: 86827E2A
	s_cselect_b32 s4, 4, s4                                    // 00000000372C: 85040484
	s_and_b64 s[2:3], s[44:45], exec                           // 000000003730: 86827E2C
	s_cselect_b32 s4, 5, s4                                    // 000000003734: 85040485
	s_and_b64 s[2:3], s[46:47], exec                           // 000000003738: 86827E2E
	s_cselect_b32 s4, 6, s4                                    // 00000000373C: 85040486
	s_and_b64 s[2:3], s[48:49], exec                           // 000000003740: 86827E30
	s_cselect_b32 s38, 7, s4                                   // 000000003744: 85260487
	v_cmp_eq_u32_e64 s[2:3], s38, v1                           // 000000003748: D0CA0002 00020226
	v_cmp_ne_u32_e32 vcc, s38, v1                              // 000000003750: 7D9A0226
	s_and_saveexec_b64 s[40:41], vcc                           // 000000003754: BEA8206A
	s_cbranch_execz 431                                        // 000000003758: BF8801AF <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1018>
	v_cmp_gt_i32_e32 vcc, v7, v6                               // 00000000375C: 7D880D07
	v_mov_b32_e32 v10, 0                                       // 000000003760: 7E140280
	v_mov_b32_e32 v11, 0                                       // 000000003764: 7E160280
	v_mov_b32_e32 v12, 0                                       // 000000003768: 7E180280
	v_mov_b32_e32 v13, 0                                       // 00000000376C: 7E1A0280
	v_mov_b32_e32 v14, 0                                       // 000000003770: 7E1C0280
	v_mov_b32_e32 v15, 0                                       // 000000003774: 7E1E0280
	v_mov_b32_e32 v16, 0                                       // 000000003778: 7E200280
	v_mov_b32_e32 v17, 0                                       // 00000000377C: 7E220280
	s_and_saveexec_b64 s[42:43], vcc                           // 000000003780: BEAA206A
	s_cbranch_execz 284                                        // 000000003784: BF88011C <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xdf8>
	v_add_co_u32_e32 v8, vcc, 32, v2                           // 000000003788: 321004A0
	s_ashr_i32 s45, s23, 31                                    // 00000000378C: 902D9F17
	s_mov_b32 s44, s23                                         // 000000003790: BEAC0017
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000003794: 38120680
	v_cmp_gt_u64_e64 s[6:7], s[44:45], v[8:9]                  // 000000003798: D0EC0006 0002102C
	v_add_co_u32_e32 v8, vcc, 64, v2                           // 0000000037A0: 321004C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000037A4: 38120680
	v_cmp_gt_u64_e64 s[8:9], s[44:45], v[8:9]                  // 0000000037A8: D0EC0008 0002102C
	v_add_co_u32_e32 v8, vcc, 0x60, v2                         // 0000000037B0: 321004FF 00000060
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000037B8: 38120680
	v_cmp_gt_u64_e64 s[10:11], s[44:45], v[8:9]                // 0000000037BC: D0EC000A 0002102C
	v_add_co_u32_e32 v8, vcc, 0x80, v2                         // 0000000037C4: 321004FF 00000080
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000037CC: 38120680
	v_cmp_gt_u64_e64 s[12:13], s[44:45], v[8:9]                // 0000000037D0: D0EC000C 0002102C
	v_add_co_u32_e32 v8, vcc, 0xa0, v2                         // 0000000037D8: 321004FF 000000A0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000037E0: 38120680
	v_cmp_gt_u64_e64 s[14:15], s[44:45], v[8:9]                // 0000000037E4: D0EC000E 0002102C
	v_add_co_u32_e32 v8, vcc, 0xc0, v2                         // 0000000037EC: 321004FF 000000C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000037F4: 38120680
	v_cmp_gt_u64_e64 s[16:17], s[44:45], v[8:9]                // 0000000037F8: D0EC0010 0002102C
	v_add_co_u32_e32 v8, vcc, 0xe0, v2                         // 000000003800: 321004FF 000000E0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000003808: 38120680
	v_cmp_gt_u64_e64 s[4:5], s[44:45], v[2:3]                  // 00000000380C: D0EC0004 0002042C
	v_cmp_gt_u64_e32 vcc, s[44:45], v[8:9]                     // 000000003814: 7DD8102C
	s_mov_b64 s[46:47], 0                                      // 000000003818: BEAE0180
	v_mov_b32_e32 v17, 0                                       // 00000000381C: 7E220280
	v_mov_b32_e32 v16, 0                                       // 000000003820: 7E200280
	v_mov_b32_e32 v15, 0                                       // 000000003824: 7E1E0280
	v_mov_b32_e32 v14, 0                                       // 000000003828: 7E1C0280
	v_mov_b32_e32 v13, 0                                       // 00000000382C: 7E1A0280
	v_mov_b32_e32 v12, 0                                       // 000000003830: 7E180280
	v_mov_b32_e32 v11, 0                                       // 000000003834: 7E160280
	v_mov_b32_e32 v10, 0                                       // 000000003838: 7E140280
	v_mov_b32_e32 v18, v6                                      // 00000000383C: 7E240306
	s_branch 8                                                 // 000000003840: BF820008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xa64>
	s_or_b64 exec, exec, s[50:51]                              // 000000003844: 87FE327E
	s_or_b64 exec, exec, s[48:49]                              // 000000003848: 87FE307E
	v_add_u32_e32 v18, v19, v18                                // 00000000384C: 68242513
	v_cmp_ge_i32_e64 s[18:19], v18, v7                         // 000000003850: D0C60012 00020F12
	s_or_b64 s[46:47], s[18:19], s[46:47]                      // 000000003858: 87AE2E12
	s_andn2_b64 exec, exec, s[46:47]                           // 00000000385C: 89FE2E7E
	s_cbranch_execz 228                                        // 000000003860: BF8800E4 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xdf4>
	v_sub_u32_e32 v8, v7, v18                                  // 000000003864: 6A102507
	v_min_i32_e32 v19, 32, v8                                  // 000000003868: 182610A0
	v_cmp_lt_i32_e64 s[18:19], v0, v19                         // 00000000386C: D0C10012 00022700
	s_waitcnt vmcnt(1)                                         // 000000003874: BF8C0F71
	v_mov_b32_e32 v20, 0                                       // 000000003878: 7E280280
	s_waitcnt vmcnt(0)                                         // 00000000387C: BF8C0F70
	v_mov_b32_e32 v21, 0                                       // 000000003880: 7E2A0280
	s_and_saveexec_b64 s[48:49], s[18:19]                      // 000000003884: BEB02012
	s_cbranch_execz 20                                         // 000000003888: BF880014 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xadc>
	v_add_u32_e32 v20, v18, v0                                 // 00000000388C: 68280112
	v_ashrrev_i32_e32 v21, 31, v20                             // 000000003890: 222A289F
	v_lshlrev_b64 v[21:22], 2, v[20:21]                        // 000000003894: D28F0015 00022882
	v_mov_b32_e32 v9, s25                                      // 00000000389C: 7E120219
	v_add_co_u32_e64 v23, s[18:19], s24, v21                   // 0000000038A0: D1191217 00022A18
	s_waitcnt lgkmcnt(0)                                       // 0000000038A8: BF8CC07F
	v_addc_co_u32_e64 v24, s[18:19], v9, v22, s[18:19]         // 0000000038AC: D11C1218 004A2D09
	v_mov_b32_e32 v9, s27                                      // 0000000038B4: 7E12021B
	v_add_co_u32_e64 v21, s[18:19], s26, v21                   // 0000000038B8: D1191215 00022A1A
	v_addc_co_u32_e64 v22, s[18:19], v9, v22, s[18:19]         // 0000000038C0: D11C1216 004A2D09
	global_load_dword v20, v[23:24], off                       // 0000000038C8: DC508000 147F0017
	s_nop 0                                                    // 0000000038D0: BF800000
	global_load_dword v21, v[21:22], off                       // 0000000038D4: DC508000 157F0015
	s_or_b64 exec, exec, s[48:49]                              // 0000000038DC: 87FE307E
	v_cmp_lt_i32_e64 s[18:19], 0, v8                           // 0000000038E0: D0C10012 00021080
	s_and_saveexec_b64 s[48:49], s[18:19]                      // 0000000038E8: BEB02012
	s_cbranch_execz 65494                                      // 0000000038EC: BF88FFD6 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xa48>
	v_mbcnt_lo_u32_b32 v8, -1, 0                               // 0000000038F0: D28C0008 000100C1
	v_mbcnt_hi_u32_b32 v8, -1, v8                              // 0000000038F8: D28D0008 000210C1
	s_mov_b32 s33, 0                                           // 000000003900: BEA10080
	v_and_b32_e32 v22, 32, v8                                  // 000000003904: 262C10A0
	v_max_i32_e32 v23, 1, v19                                  // 000000003908: 1A2E2681
	s_mov_b64 s[50:51], 0                                      // 00000000390C: BEB20180
	s_branch 7                                                 // 000000003910: BF820007 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb30>
	s_or_b64 exec, exec, s[52:53]                              // 000000003914: 87FE347E
	s_add_i32 s33, s33, 1                                      // 000000003918: 81218121
	v_cmp_eq_u32_e64 s[18:19], s33, v23                        // 00000000391C: D0CA0012 00022E21
	s_or_b64 s[50:51], s[18:19], s[50:51]                      // 000000003924: 87B23212
	s_andn2_b64 exec, exec, s[50:51]                           // 000000003928: 89FE327E
	s_cbranch_execz 65477                                      // 00000000392C: BF88FFC5 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xa44>
	v_or_b32_e32 v8, s33, v22                                  // 000000003930: 28102C21
	v_lshlrev_b32_e32 v8, 2, v8                                // 000000003934: 24101082
	s_waitcnt vmcnt(1)                                         // 000000003938: BF8C0F71
	ds_bpermute_b32 v9, v8, v20                                // 00000000393C: D87E0000 09001408
	s_waitcnt vmcnt(0) lgkmcnt(1)                              // 000000003944: BF8C0170
	ds_bpermute_b32 v24, v8, v21                               // 000000003948: D87E0000 18001508
	s_waitcnt lgkmcnt(1)                                       // 000000003950: BF8CC17F
	v_mad_i64_i32 v[8:9], s[18:19], v9, s44, 0                 // 000000003954: D1E91208 02005909
	s_and_saveexec_b64 s[52:53], s[4:5]                        // 00000000395C: BEB42004
	s_cbranch_execnz 22                                        // 000000003960: BF890016 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xbbc>
	s_or_b64 exec, exec, s[52:53]                              // 000000003964: 87FE347E
	s_and_saveexec_b64 s[52:53], s[6:7]                        // 000000003968: BEB42006
	s_cbranch_execnz 37                                        // 00000000396C: BF890025 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xc04>
	s_or_b64 exec, exec, s[52:53]                              // 000000003970: 87FE347E
	s_and_saveexec_b64 s[52:53], s[8:9]                        // 000000003974: BEB42008
	s_cbranch_execnz 52                                        // 000000003978: BF890034 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xc4c>
	s_or_b64 exec, exec, s[52:53]                              // 00000000397C: 87FE347E
	s_and_saveexec_b64 s[52:53], s[10:11]                      // 000000003980: BEB4200A
	s_cbranch_execnz 67                                        // 000000003984: BF890043 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xc94>
	s_or_b64 exec, exec, s[52:53]                              // 000000003988: 87FE347E
	s_and_saveexec_b64 s[52:53], s[12:13]                      // 00000000398C: BEB4200C
	s_cbranch_execnz 82                                        // 000000003990: BF890052 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xcdc>
	s_or_b64 exec, exec, s[52:53]                              // 000000003994: 87FE347E
	s_and_saveexec_b64 s[52:53], s[14:15]                      // 000000003998: BEB4200E
	s_cbranch_execnz 97                                        // 00000000399C: BF890061 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xd24>
	s_or_b64 exec, exec, s[52:53]                              // 0000000039A0: 87FE347E
	s_and_saveexec_b64 s[52:53], s[16:17]                      // 0000000039A4: BEB42010
	s_cbranch_execnz 112                                       // 0000000039A8: BF890070 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xd6c>
	s_or_b64 exec, exec, s[52:53]                              // 0000000039AC: 87FE347E
	s_and_saveexec_b64 s[52:53], vcc                           // 0000000039B0: BEB4206A
	s_cbranch_execz 65495                                      // 0000000039B4: BF88FFD7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb14>
	s_branch 126                                               // 0000000039B8: BF82007E <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xdb4>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 0000000039BC: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 0000000039C4: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 0000000039CC: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 0000000039D4: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 0000000039D8: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 0000000039E0: D11C121A 004A351B
	global_load_dword v25, v[25:26], off                       // 0000000039E8: DC508000 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000039F0: BF8C0070
	v_fmac_f32_e32 v17, v25, v24                               // 0000000039F4: 76223119
	s_or_b64 exec, exec, s[52:53]                              // 0000000039F8: 87FE347E
	s_and_saveexec_b64 s[52:53], s[6:7]                        // 0000000039FC: BEB42006
	s_cbranch_execz 65499                                      // 000000003A00: BF88FFDB <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb70>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 000000003A04: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 000000003A0C: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000003A14: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000003A1C: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 000000003A20: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 000000003A28: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:128            // 000000003A30: DC508080 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003A38: BF8C0070
	v_fmac_f32_e32 v16, v25, v24                               // 000000003A3C: 76203119
	s_or_b64 exec, exec, s[52:53]                              // 000000003A40: 87FE347E
	s_and_saveexec_b64 s[52:53], s[8:9]                        // 000000003A44: BEB42008
	s_cbranch_execz 65484                                      // 000000003A48: BF88FFCC <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb7c>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 000000003A4C: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 000000003A54: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000003A5C: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000003A64: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 000000003A68: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 000000003A70: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:256            // 000000003A78: DC508100 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003A80: BF8C0070
	v_fmac_f32_e32 v15, v25, v24                               // 000000003A84: 761E3119
	s_or_b64 exec, exec, s[52:53]                              // 000000003A88: 87FE347E
	s_and_saveexec_b64 s[52:53], s[10:11]                      // 000000003A8C: BEB4200A
	s_cbranch_execz 65469                                      // 000000003A90: BF88FFBD <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb88>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 000000003A94: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 000000003A9C: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000003AA4: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000003AAC: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 000000003AB0: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 000000003AB8: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:384            // 000000003AC0: DC508180 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003AC8: BF8C0070
	v_fmac_f32_e32 v14, v25, v24                               // 000000003ACC: 761C3119
	s_or_b64 exec, exec, s[52:53]                              // 000000003AD0: 87FE347E
	s_and_saveexec_b64 s[52:53], s[12:13]                      // 000000003AD4: BEB4200C
	s_cbranch_execz 65454                                      // 000000003AD8: BF88FFAE <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb94>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 000000003ADC: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 000000003AE4: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000003AEC: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000003AF4: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 000000003AF8: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 000000003B00: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:512            // 000000003B08: DC508200 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003B10: BF8C0070
	v_fmac_f32_e32 v13, v25, v24                               // 000000003B14: 761A3119
	s_or_b64 exec, exec, s[52:53]                              // 000000003B18: 87FE347E
	s_and_saveexec_b64 s[52:53], s[14:15]                      // 000000003B1C: BEB4200E
	s_cbranch_execz 65439                                      // 000000003B20: BF88FF9F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xba0>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 000000003B24: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 000000003B2C: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000003B34: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000003B3C: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 000000003B40: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 000000003B48: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:640            // 000000003B50: DC508280 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003B58: BF8C0070
	v_fmac_f32_e32 v12, v25, v24                               // 000000003B5C: 76183119
	s_or_b64 exec, exec, s[52:53]                              // 000000003B60: 87FE347E
	s_and_saveexec_b64 s[52:53], s[16:17]                      // 000000003B64: BEB42010
	s_cbranch_execz 65424                                      // 000000003B68: BF88FF90 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xbac>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 000000003B6C: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 000000003B74: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000003B7C: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000003B84: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 000000003B88: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 000000003B90: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:768            // 000000003B98: DC508300 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003BA0: BF8C0070
	v_fmac_f32_e32 v11, v25, v24                               // 000000003BA4: 76163119
	s_or_b64 exec, exec, s[52:53]                              // 000000003BA8: 87FE347E
	s_and_saveexec_b64 s[52:53], vcc                           // 000000003BAC: BEB4206A
	s_cbranch_execz 65368                                      // 000000003BB0: BF88FF58 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb14>
	v_add_co_u32_e64 v8, s[18:19], v8, v2                      // 000000003BB4: D1191208 00020508
	v_addc_co_u32_e64 v9, s[18:19], v9, v3, s[18:19]           // 000000003BBC: D11C1209 004A0709
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 000000003BC4: D28F0008 00021082
	v_mov_b32_e32 v25, s29                                     // 000000003BCC: 7E32021D
	v_add_co_u32_e64 v8, s[18:19], s28, v8                     // 000000003BD0: D1191208 0002101C
	v_addc_co_u32_e64 v9, s[18:19], v25, v9, s[18:19]          // 000000003BD8: D11C1209 004A1319
	global_load_dword v8, v[8:9], off offset:896               // 000000003BE0: DC508380 087F0008
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003BE8: BF8C0070
	v_fmac_f32_e32 v10, v8, v24                                // 000000003BEC: 76143108
	s_branch 65352                                             // 000000003BF0: BF82FF48 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb14>
	s_or_b64 exec, exec, s[46:47]                              // 000000003BF4: 87FE2E7E
	s_or_b64 exec, exec, s[42:43]                              // 000000003BF8: 87FE2A7E
	s_and_b64 exec, exec, s[0:1]                               // 000000003BFC: 86FE007E
	s_cbranch_execz 133                                        // 000000003C00: BF880085 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1018>
	s_ashr_i32 s5, s23, 31                                     // 000000003C04: 90059F17
	v_mul_lo_u32 v18, v5, s23                                  // 000000003C08: D2850012 00002F05
	v_mul_lo_u32 v19, v4, s5                                   // 000000003C10: D2850013 00000B04
	v_mad_u64_u32 v[8:9], s[6:7], v4, s23, 0                   // 000000003C18: D1E80608 02002F04
	s_mov_b32 s4, s23                                          // 000000003C20: BE840017
	v_cmp_gt_u64_e32 vcc, s[4:5], v[2:3]                       // 000000003C24: 7DD80404
	v_add3_u32 v9, v9, v19, v18                                // 000000003C28: D1FF0009 044A2709
	s_and_saveexec_b64 s[6:7], vcc                             // 000000003C30: BE86206A
	s_cbranch_execz 10                                         // 000000003C34: BF88000A <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xe60>
	v_add_co_u32_e32 v18, vcc, v8, v2                          // 000000003C38: 32240508
	v_addc_co_u32_e32 v19, vcc, v9, v3, vcc                    // 000000003C3C: 38260709
	v_lshlrev_b64 v[18:19], 2, v[18:19]                        // 000000003C40: D28F0012 00022482
	s_waitcnt vmcnt(1)                                         // 000000003C48: BF8C0F71
	v_mov_b32_e32 v20, s21                                     // 000000003C4C: 7E280215
	v_add_co_u32_e32 v18, vcc, s20, v18                        // 000000003C50: 32242414
	v_addc_co_u32_e32 v19, vcc, v20, v19, vcc                  // 000000003C54: 38262714
	global_store_dword v[18:19], v17, off                      // 000000003C58: DC708000 007F1112
	s_or_b64 exec, exec, s[6:7]                                // 000000003C60: 87FE067E
	v_add_co_u32_e32 v17, vcc, 32, v2                          // 000000003C64: 322204A0
	v_addc_co_u32_e32 v18, vcc, 0, v3, vcc                     // 000000003C68: 38240680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[17:18]                     // 000000003C6C: 7DD82204
	s_and_saveexec_b64 s[6:7], vcc                             // 000000003C70: BE86206A
	s_cbranch_execz 9                                          // 000000003C74: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xe9c>
	v_add_co_u32_e32 v17, vcc, v8, v2                          // 000000003C78: 32220508
	v_addc_co_u32_e32 v18, vcc, v9, v3, vcc                    // 000000003C7C: 38240709
	v_lshlrev_b64 v[17:18], 2, v[17:18]                        // 000000003C80: D28F0011 00022282
	v_mov_b32_e32 v19, s21                                     // 000000003C88: 7E260215
	v_add_co_u32_e32 v17, vcc, s20, v17                        // 000000003C8C: 32222214
	v_addc_co_u32_e32 v18, vcc, v19, v18, vcc                  // 000000003C90: 38242513
	global_store_dword v[17:18], v16, off offset:128           // 000000003C94: DC708080 007F1011
	s_or_b64 exec, exec, s[6:7]                                // 000000003C9C: 87FE067E
	v_add_co_u32_e32 v16, vcc, 64, v2                          // 000000003CA0: 322004C0
	v_addc_co_u32_e32 v17, vcc, 0, v3, vcc                     // 000000003CA4: 38220680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[16:17]                     // 000000003CA8: 7DD82004
	s_and_saveexec_b64 s[6:7], vcc                             // 000000003CAC: BE86206A
	s_cbranch_execz 9                                          // 000000003CB0: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xed8>
	v_add_co_u32_e32 v16, vcc, v8, v2                          // 000000003CB4: 32200508
	v_addc_co_u32_e32 v17, vcc, v9, v3, vcc                    // 000000003CB8: 38220709
	v_lshlrev_b64 v[16:17], 2, v[16:17]                        // 000000003CBC: D28F0010 00022082
	v_mov_b32_e32 v18, s21                                     // 000000003CC4: 7E240215
	v_add_co_u32_e32 v16, vcc, s20, v16                        // 000000003CC8: 32202014
	v_addc_co_u32_e32 v17, vcc, v18, v17, vcc                  // 000000003CCC: 38222312
	global_store_dword v[16:17], v15, off offset:256           // 000000003CD0: DC708100 007F0F10
	s_or_b64 exec, exec, s[6:7]                                // 000000003CD8: 87FE067E
	v_add_co_u32_e32 v15, vcc, 0x60, v2                        // 000000003CDC: 321E04FF 00000060
	v_addc_co_u32_e32 v16, vcc, 0, v3, vcc                     // 000000003CE4: 38200680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[15:16]                     // 000000003CE8: 7DD81E04
	s_and_saveexec_b64 s[6:7], vcc                             // 000000003CEC: BE86206A
	s_cbranch_execz 9                                          // 000000003CF0: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xf18>
	v_add_co_u32_e32 v15, vcc, v8, v2                          // 000000003CF4: 321E0508
	v_addc_co_u32_e32 v16, vcc, v9, v3, vcc                    // 000000003CF8: 38200709
	v_lshlrev_b64 v[15:16], 2, v[15:16]                        // 000000003CFC: D28F000F 00021E82
	v_mov_b32_e32 v17, s21                                     // 000000003D04: 7E220215
	v_add_co_u32_e32 v15, vcc, s20, v15                        // 000000003D08: 321E1E14
	v_addc_co_u32_e32 v16, vcc, v17, v16, vcc                  // 000000003D0C: 38202111
	global_store_dword v[15:16], v14, off offset:384           // 000000003D10: DC708180 007F0E0F
	s_or_b64 exec, exec, s[6:7]                                // 000000003D18: 87FE067E
	v_add_co_u32_e32 v14, vcc, 0x80, v2                        // 000000003D1C: 321C04FF 00000080
	v_addc_co_u32_e32 v15, vcc, 0, v3, vcc                     // 000000003D24: 381E0680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[14:15]                     // 000000003D28: 7DD81C04
	s_and_saveexec_b64 s[6:7], vcc                             // 000000003D2C: BE86206A
	s_cbranch_execz 9                                          // 000000003D30: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xf58>
	v_add_co_u32_e32 v14, vcc, v8, v2                          // 000000003D34: 321C0508
	v_addc_co_u32_e32 v15, vcc, v9, v3, vcc                    // 000000003D38: 381E0709
	v_lshlrev_b64 v[14:15], 2, v[14:15]                        // 000000003D3C: D28F000E 00021C82
	v_mov_b32_e32 v16, s21                                     // 000000003D44: 7E200215
	v_add_co_u32_e32 v14, vcc, s20, v14                        // 000000003D48: 321C1C14
	v_addc_co_u32_e32 v15, vcc, v16, v15, vcc                  // 000000003D4C: 381E1F10
	global_store_dword v[14:15], v13, off offset:512           // 000000003D50: DC708200 007F0D0E
	s_or_b64 exec, exec, s[6:7]                                // 000000003D58: 87FE067E
	v_add_co_u32_e32 v13, vcc, 0xa0, v2                        // 000000003D5C: 321A04FF 000000A0
	v_addc_co_u32_e32 v14, vcc, 0, v3, vcc                     // 000000003D64: 381C0680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[13:14]                     // 000000003D68: 7DD81A04
	s_and_saveexec_b64 s[6:7], vcc                             // 000000003D6C: BE86206A
	s_cbranch_execz 9                                          // 000000003D70: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xf98>
	v_add_co_u32_e32 v13, vcc, v8, v2                          // 000000003D74: 321A0508
	v_addc_co_u32_e32 v14, vcc, v9, v3, vcc                    // 000000003D78: 381C0709
	v_lshlrev_b64 v[13:14], 2, v[13:14]                        // 000000003D7C: D28F000D 00021A82
	v_mov_b32_e32 v15, s21                                     // 000000003D84: 7E1E0215
	v_add_co_u32_e32 v13, vcc, s20, v13                        // 000000003D88: 321A1A14
	v_addc_co_u32_e32 v14, vcc, v15, v14, vcc                  // 000000003D8C: 381C1D0F
	global_store_dword v[13:14], v12, off offset:640           // 000000003D90: DC708280 007F0C0D
	s_or_b64 exec, exec, s[6:7]                                // 000000003D98: 87FE067E
	v_add_co_u32_e32 v12, vcc, 0xc0, v2                        // 000000003D9C: 321804FF 000000C0
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 000000003DA4: 381A0680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[12:13]                     // 000000003DA8: 7DD81804
	s_and_saveexec_b64 s[6:7], vcc                             // 000000003DAC: BE86206A
	s_cbranch_execz 9                                          // 000000003DB0: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xfd8>
	v_add_co_u32_e32 v12, vcc, v8, v2                          // 000000003DB4: 32180508
	v_addc_co_u32_e32 v13, vcc, v9, v3, vcc                    // 000000003DB8: 381A0709
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000003DBC: D28F000C 00021882
	v_mov_b32_e32 v14, s21                                     // 000000003DC4: 7E1C0215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000003DC8: 32181814
	v_addc_co_u32_e32 v13, vcc, v14, v13, vcc                  // 000000003DCC: 381A1B0E
	global_store_dword v[12:13], v11, off offset:768           // 000000003DD0: DC708300 007F0B0C
	s_or_b64 exec, exec, s[6:7]                                // 000000003DD8: 87FE067E
	v_add_co_u32_e32 v11, vcc, 0xe0, v2                        // 000000003DDC: 321604FF 000000E0
	v_addc_co_u32_e32 v12, vcc, 0, v3, vcc                     // 000000003DE4: 38180680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[11:12]                     // 000000003DE8: 7DD81604
	s_and_b64 exec, exec, vcc                                  // 000000003DEC: 86FE6A7E
	s_cbranch_execz 9                                          // 000000003DF0: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1018>
	v_add_co_u32_e32 v8, vcc, v8, v2                           // 000000003DF4: 32100508
	v_addc_co_u32_e32 v9, vcc, v9, v3, vcc                     // 000000003DF8: 38120709
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 000000003DFC: D28F0008 00021082
	v_mov_b32_e32 v11, s21                                     // 000000003E04: 7E160215
	v_add_co_u32_e32 v8, vcc, s20, v8                          // 000000003E08: 32101014
	v_addc_co_u32_e32 v9, vcc, v11, v9, vcc                    // 000000003E0C: 3812130B
	global_store_dword v[8:9], v10, off offset:896             // 000000003E10: DC708380 007F0A08
	s_or_b64 exec, exec, s[40:41]                              // 000000003E18: 87FE287E
	s_mov_b32 s39, 0                                           // 000000003E1C: BEA70080
	s_lshl_b64 s[4:5], s[38:39], 2                             // 000000003E20: 8E848226
	s_add_u32 s4, s36, s4                                      // 000000003E24: 80040424
	s_addc_u32 s5, s37, s5                                     // 000000003E28: 82050525
	v_mad_i64_i32 v[8:9], s[6:7], s22, v1, 0                   // 000000003E2C: D1E90608 02020216
	s_load_dword s36, s[4:5], 0x0                              // 000000003E34: C0020902 00000000
	s_ashr_i32 s4, s22, 31                                     // 000000003E3C: 90049F16
	v_alignbit_b32 v10, v9, v8, 3                              // 000000003E40: D1CE000A 020E1109
	v_add_co_u32_e32 v8, vcc, s22, v8                          // 000000003E48: 32101016
	s_waitcnt lgkmcnt(0)                                       // 000000003E4C: BF8CC07F
	v_add_u32_e32 v30, s36, v10                                // 000000003E50: 683C1424
	v_mov_b32_e32 v10, s4                                      // 000000003E54: 7E140204
	v_addc_co_u32_e32 v9, vcc, v9, v10, vcc                    // 000000003E58: 38121509
	v_alignbit_b32 v8, v9, v8, 3                               // 000000003E5C: D1CE0008 020E1109
	v_add_u32_e32 v31, s36, v8                                 // 000000003E64: 683E1024
	v_mov_b32_e32 v8, 0                                        // 000000003E68: 7E100280
	v_mov_b32_e32 v9, 0                                        // 000000003E6C: 7E120280
	v_mov_b32_e32 v13, v9                                      // 000000003E70: 7E1A0309
	v_mov_b32_e32 v11, v9                                      // 000000003E74: 7E160309
	v_mov_b32_e32 v19, v9                                      // 000000003E78: 7E260309
	v_mov_b32_e32 v17, v9                                      // 000000003E7C: 7E220309
	v_mov_b32_e32 v23, v9                                      // 000000003E80: 7E2E0309
	s_waitcnt vmcnt(0)                                         // 000000003E84: BF8C0F70
	v_mov_b32_e32 v21, v9                                      // 000000003E88: 7E2A0309
	v_mov_b32_e32 v25, v9                                      // 000000003E8C: 7E320309
	v_mov_b32_e32 v15, v9                                      // 000000003E90: 7E1E0309
	v_cmp_gt_i32_e32 vcc, v31, v30                             // 000000003E94: 7D883D1F
	v_mov_b32_e32 v12, v8                                      // 000000003E98: 7E180308
	v_mov_b32_e32 v10, v8                                      // 000000003E9C: 7E140308
	v_mov_b32_e32 v18, v8                                      // 000000003EA0: 7E240308
	v_mov_b32_e32 v16, v8                                      // 000000003EA4: 7E200308
	v_mov_b32_e32 v22, v8                                      // 000000003EA8: 7E2C0308
	v_mov_b32_e32 v20, v8                                      // 000000003EAC: 7E280308
	v_mov_b32_e32 v24, v8                                      // 000000003EB0: 7E300308
	v_mov_b32_e32 v14, v8                                      // 000000003EB4: 7E1C0308
	s_and_saveexec_b64 s[40:41], vcc                           // 000000003EB8: BEA8206A
	s_cbranch_execz 342                                        // 000000003EBC: BF880156 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1618>
	v_add_co_u32_e32 v8, vcc, 32, v2                           // 000000003EC0: 321004A0
	s_ashr_i32 s43, s23, 31                                    // 000000003EC4: 902B9F17
	s_mov_b32 s42, s23                                         // 000000003EC8: BEAA0017
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000003ECC: 38120680
	v_cmp_gt_u64_e64 s[6:7], s[42:43], v[8:9]                  // 000000003ED0: D0EC0006 0002102A
	v_add_co_u32_e32 v8, vcc, 64, v2                           // 000000003ED8: 321004C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000003EDC: 38120680
	v_cmp_gt_u64_e64 s[8:9], s[42:43], v[8:9]                  // 000000003EE0: D0EC0008 0002102A
	v_add_co_u32_e32 v8, vcc, 0x60, v2                         // 000000003EE8: 321004FF 00000060
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000003EF0: 38120680
	v_cmp_gt_u64_e64 s[10:11], s[42:43], v[8:9]                // 000000003EF4: D0EC000A 0002102A
	v_add_co_u32_e32 v8, vcc, 0x80, v2                         // 000000003EFC: 321004FF 00000080
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000003F04: 38120680
	v_cmp_gt_u64_e64 s[12:13], s[42:43], v[8:9]                // 000000003F08: D0EC000C 0002102A
	v_add_co_u32_e32 v8, vcc, 0xa0, v2                         // 000000003F10: 321004FF 000000A0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000003F18: 38120680
	v_cmp_gt_u64_e64 s[14:15], s[42:43], v[8:9]                // 000000003F1C: D0EC000E 0002102A
	v_add_co_u32_e32 v8, vcc, 0xc0, v2                         // 000000003F24: 321004FF 000000C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000003F2C: 38120680
	v_cmp_gt_u64_e64 s[16:17], s[42:43], v[8:9]                // 000000003F30: D0EC0010 0002102A
	v_add_co_u32_e32 v8, vcc, 0xe0, v2                         // 000000003F38: 321004FF 000000E0
	v_mov_b32_e32 v14, 0                                       // 000000003F40: 7E1C0280
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000003F44: 38120680
	v_mov_b32_e32 v15, 0                                       // 000000003F48: 7E1E0280
	v_cmp_gt_u64_e64 s[4:5], s[42:43], v[2:3]                  // 000000003F4C: D0EC0004 0002042A
	v_cmp_gt_u64_e32 vcc, s[42:43], v[8:9]                     // 000000003F54: 7DD8102A
	v_mov_b32_e32 v25, v15                                     // 000000003F58: 7E32030F
	v_mov_b32_e32 v21, v15                                     // 000000003F5C: 7E2A030F
	v_mov_b32_e32 v23, v15                                     // 000000003F60: 7E2E030F
	v_mov_b32_e32 v17, v15                                     // 000000003F64: 7E22030F
	v_mov_b32_e32 v19, v15                                     // 000000003F68: 7E26030F
	v_mov_b32_e32 v10, v14                                     // 000000003F6C: 7E14030E
	v_mov_b32_e32 v12, v14                                     // 000000003F70: 7E18030E
	v_mov_b32_e32 v8, v14                                      // 000000003F74: 7E10030E
	s_mov_b64 s[44:45], 0                                      // 000000003F78: BEAC0180
	v_mov_b32_e32 v24, v14                                     // 000000003F7C: 7E30030E
	v_mov_b32_e32 v20, v14                                     // 000000003F80: 7E28030E
	v_mov_b32_e32 v22, v14                                     // 000000003F84: 7E2C030E
	v_mov_b32_e32 v16, v14                                     // 000000003F88: 7E20030E
	v_mov_b32_e32 v18, v14                                     // 000000003F8C: 7E24030E
	v_mov_b32_e32 v11, v15                                     // 000000003F90: 7E16030F
	v_mov_b32_e32 v13, v15                                     // 000000003F94: 7E1A030F
	v_mov_b32_e32 v9, v15                                      // 000000003F98: 7E12030F
	s_branch 8                                                 // 000000003F9C: BF820008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x11c0>
	s_or_b64 exec, exec, s[48:49]                              // 000000003FA0: 87FE307E
	s_or_b64 exec, exec, s[46:47]                              // 000000003FA4: 87FE2E7E
	v_add_u32_e32 v30, v32, v30                                // 000000003FA8: 683C3D20
	v_cmp_le_i32_e64 s[18:19], v31, v30                        // 000000003FAC: D0C30012 00023D1F
	s_or_b64 s[44:45], s[18:19], s[44:45]                      // 000000003FB4: 87AC2C12
	s_andn2_b64 exec, exec, s[44:45]                           // 000000003FB8: 89FE2C7E
	s_cbranch_execz 277                                        // 000000003FBC: BF880115 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1614>
	v_sub_u32_e32 v26, v31, v30                                // 000000003FC0: 6A343D1F
	v_min_i32_e32 v32, 32, v26                                 // 000000003FC4: 184034A0
	v_cmp_lt_i32_e64 s[18:19], v0, v32                         // 000000003FC8: D0C10012 00024100
	s_waitcnt vmcnt(1)                                         // 000000003FD0: BF8C0F71
	v_mov_b32_e32 v33, 0                                       // 000000003FD4: 7E420280
	s_waitcnt vmcnt(0)                                         // 000000003FD8: BF8C0F70
	v_mov_b32_e32 v34, 0                                       // 000000003FDC: 7E440280
	s_and_saveexec_b64 s[46:47], s[18:19]                      // 000000003FE0: BEAE2012
	s_cbranch_execz 19                                         // 000000003FE4: BF880013 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1234>
	v_add_u32_e32 v27, v30, v0                                 // 000000003FE8: 6836011E
	v_ashrrev_i32_e32 v28, 31, v27                             // 000000003FEC: 2238369F
	v_lshlrev_b64 v[27:28], 2, v[27:28]                        // 000000003FF0: D28F001B 00023682
	v_mov_b32_e32 v29, s25                                     // 000000003FF8: 7E3A0219
	v_add_co_u32_e64 v33, s[18:19], s24, v27                   // 000000003FFC: D1191221 00023618
	v_addc_co_u32_e64 v34, s[18:19], v29, v28, s[18:19]        // 000000004004: D11C1222 004A391D
	v_mov_b32_e32 v29, s27                                     // 00000000400C: 7E3A021B
	v_add_co_u32_e64 v27, s[18:19], s26, v27                   // 000000004010: D119121B 0002361A
	v_addc_co_u32_e64 v28, s[18:19], v29, v28, s[18:19]        // 000000004018: D11C121C 004A391D
	global_load_dword v33, v[33:34], off                       // 000000004020: DC508000 217F0021
	s_nop 0                                                    // 000000004028: BF800000
	global_load_dword v34, v[27:28], off                       // 00000000402C: DC508000 227F001B
	s_or_b64 exec, exec, s[46:47]                              // 000000004034: 87FE2E7E
	v_cmp_lt_i32_e64 s[18:19], 0, v26                          // 000000004038: D0C10012 00023480
	s_and_saveexec_b64 s[46:47], s[18:19]                      // 000000004040: BEAE2012
	s_cbranch_execz 65495                                      // 000000004044: BF88FFD7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x11a4>
	v_mbcnt_lo_u32_b32 v26, -1, 0                              // 000000004048: D28C001A 000100C1
	v_mbcnt_hi_u32_b32 v26, -1, v26                            // 000000004050: D28D001A 000234C1
	s_mov_b32 s33, 0                                           // 000000004058: BEA10080
	v_and_b32_e32 v35, 32, v26                                 // 00000000405C: 264634A0
	v_max_i32_e32 v36, 1, v32                                  // 000000004060: 1A484081
	s_mov_b64 s[48:49], 0                                      // 000000004064: BEB00180
	s_branch 7                                                 // 000000004068: BF820007 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1288>
	s_or_b64 exec, exec, s[50:51]                              // 00000000406C: 87FE327E
	s_add_i32 s33, s33, 1                                      // 000000004070: 81218121
	v_cmp_eq_u32_e64 s[18:19], s33, v36                        // 000000004074: D0CA0012 00024821
	s_or_b64 s[48:49], s[18:19], s[48:49]                      // 00000000407C: 87B03012
	s_andn2_b64 exec, exec, s[48:49]                           // 000000004080: 89FE307E
	s_cbranch_execz 65478                                      // 000000004084: BF88FFC6 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x11a0>
	v_or_b32_e32 v26, s33, v35                                 // 000000004088: 28344621
	v_lshlrev_b32_e32 v26, 2, v26                              // 00000000408C: 24343482
	s_waitcnt vmcnt(1)                                         // 000000004090: BF8C0F71
	ds_bpermute_b32 v27, v26, v33                              // 000000004094: D87E0000 1B00211A
	s_waitcnt vmcnt(0)                                         // 00000000409C: BF8C0F70
	ds_bpermute_b32 v26, v26, v34                              // 0000000040A0: D87E0000 1A00221A
	s_waitcnt lgkmcnt(1)                                       // 0000000040A8: BF8CC17F
	v_mad_i64_i32 v[28:29], s[18:19], v27, s42, 0              // 0000000040AC: D1E9121C 0200551B
	s_waitcnt lgkmcnt(0)                                       // 0000000040B4: BF8CC07F
	v_cvt_f64_f32_e32 v[26:27], v26                            // 0000000040B8: 7E34211A
	s_and_saveexec_b64 s[50:51], s[4:5]                        // 0000000040BC: BEB22004
	s_cbranch_execnz 22                                        // 0000000040C0: BF890016 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x131c>
	s_or_b64 exec, exec, s[50:51]                              // 0000000040C4: 87FE327E
	s_and_saveexec_b64 s[50:51], s[6:7]                        // 0000000040C8: BEB22006
	s_cbranch_execnz 43                                        // 0000000040CC: BF89002B <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x137c>
	s_or_b64 exec, exec, s[50:51]                              // 0000000040D0: 87FE327E
	s_and_saveexec_b64 s[50:51], s[8:9]                        // 0000000040D4: BEB22008
	s_cbranch_execnz 64                                        // 0000000040D8: BF890040 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x13dc>
	s_or_b64 exec, exec, s[50:51]                              // 0000000040DC: 87FE327E
	s_and_saveexec_b64 s[50:51], s[10:11]                      // 0000000040E0: BEB2200A
	s_cbranch_execnz 85                                        // 0000000040E4: BF890055 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x143c>
	s_or_b64 exec, exec, s[50:51]                              // 0000000040E8: 87FE327E
	s_and_saveexec_b64 s[50:51], s[12:13]                      // 0000000040EC: BEB2200C
	s_cbranch_execnz 106                                       // 0000000040F0: BF89006A <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x149c>
	s_or_b64 exec, exec, s[50:51]                              // 0000000040F4: 87FE327E
	s_and_saveexec_b64 s[50:51], s[14:15]                      // 0000000040F8: BEB2200E
	s_cbranch_execnz 127                                       // 0000000040FC: BF89007F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x14fc>
	s_or_b64 exec, exec, s[50:51]                              // 000000004100: 87FE327E
	s_and_saveexec_b64 s[50:51], s[16:17]                      // 000000004104: BEB22010
	s_cbranch_execnz 148                                       // 000000004108: BF890094 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x155c>
	s_or_b64 exec, exec, s[50:51]                              // 00000000410C: 87FE327E
	s_and_saveexec_b64 s[50:51], vcc                           // 000000004110: BEB2206A
	s_cbranch_execz 65493                                      // 000000004114: BF88FFD5 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x126c>
	s_branch 168                                               // 000000004118: BF8200A8 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x15bc>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 00000000411C: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000004124: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 00000000412C: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000004134: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000004138: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000004140: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off                       // 000000004148: DC508000 257F0025
	s_waitcnt vmcnt(0)                                         // 000000004150: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000004154: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000004158: D2810027 00024B1A
	v_fma_f64 v[14:15], v[26:27], v[37:38], v[14:15]           // 000000004160: D1CC000E 043A4B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 000000004168: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 000000004170: 87FE327E
	s_and_saveexec_b64 s[50:51], s[6:7]                        // 000000004174: BEB22006
	s_cbranch_execz 65493                                      // 000000004178: BF88FFD5 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x12d0>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 00000000417C: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000004184: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 00000000418C: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000004194: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000004198: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 0000000041A0: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:128            // 0000000041A8: DC508080 257F0025
	s_waitcnt vmcnt(0)                                         // 0000000041B0: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 0000000041B4: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 0000000041B8: D2810027 00024B1A
	v_fma_f64 v[24:25], v[26:27], v[37:38], v[24:25]           // 0000000041C0: D1CC0018 04624B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 0000000041C8: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 0000000041D0: 87FE327E
	s_and_saveexec_b64 s[50:51], s[8:9]                        // 0000000041D4: BEB22008
	s_cbranch_execz 65472                                      // 0000000041D8: BF88FFC0 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x12dc>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 0000000041DC: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 0000000041E4: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 0000000041EC: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 0000000041F4: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 0000000041F8: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000004200: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:256            // 000000004208: DC508100 257F0025
	s_waitcnt vmcnt(0)                                         // 000000004210: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000004214: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000004218: D2810027 00024B1A
	v_fma_f64 v[20:21], v[26:27], v[37:38], v[20:21]           // 000000004220: D1CC0014 04524B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 000000004228: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 000000004230: 87FE327E
	s_and_saveexec_b64 s[50:51], s[10:11]                      // 000000004234: BEB2200A
	s_cbranch_execz 65451                                      // 000000004238: BF88FFAB <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x12e8>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 00000000423C: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000004244: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 00000000424C: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000004254: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000004258: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000004260: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:384            // 000000004268: DC508180 257F0025
	s_waitcnt vmcnt(0)                                         // 000000004270: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000004274: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000004278: D2810027 00024B1A
	v_fma_f64 v[22:23], v[26:27], v[37:38], v[22:23]           // 000000004280: D1CC0016 045A4B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 000000004288: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 000000004290: 87FE327E
	s_and_saveexec_b64 s[50:51], s[12:13]                      // 000000004294: BEB2200C
	s_cbranch_execz 65430                                      // 000000004298: BF88FF96 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x12f4>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 00000000429C: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 0000000042A4: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 0000000042AC: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 0000000042B4: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 0000000042B8: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 0000000042C0: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:512            // 0000000042C8: DC508200 257F0025
	s_waitcnt vmcnt(0)                                         // 0000000042D0: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 0000000042D4: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 0000000042D8: D2810027 00024B1A
	v_fma_f64 v[16:17], v[26:27], v[37:38], v[16:17]           // 0000000042E0: D1CC0010 04424B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 0000000042E8: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 0000000042F0: 87FE327E
	s_and_saveexec_b64 s[50:51], s[14:15]                      // 0000000042F4: BEB2200E
	s_cbranch_execz 65409                                      // 0000000042F8: BF88FF81 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1300>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 0000000042FC: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000004304: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 00000000430C: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000004314: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000004318: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000004320: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:640            // 000000004328: DC508280 257F0025
	s_waitcnt vmcnt(0)                                         // 000000004330: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000004334: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000004338: D2810027 00024B1A
	v_fma_f64 v[18:19], v[26:27], v[37:38], v[18:19]           // 000000004340: D1CC0012 044A4B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 000000004348: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 000000004350: 87FE327E
	s_and_saveexec_b64 s[50:51], s[16:17]                      // 000000004354: BEB22010
	s_cbranch_execz 65388                                      // 000000004358: BF88FF6C <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x130c>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 00000000435C: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000004364: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 00000000436C: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000004374: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000004378: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000004380: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:768            // 000000004388: DC508300 257F0025
	s_waitcnt vmcnt(0)                                         // 000000004390: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000004394: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000004398: D2810027 00024B1A
	v_fma_f64 v[10:11], v[26:27], v[37:38], v[10:11]           // 0000000043A0: D1CC000A 042A4B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 0000000043A8: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 0000000043B0: 87FE327E
	s_and_saveexec_b64 s[50:51], vcc                           // 0000000043B4: BEB2206A
	s_cbranch_execz 65324                                      // 0000000043B8: BF88FF2C <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x126c>
	v_add_co_u32_e64 v28, s[18:19], v2, v28                    // 0000000043BC: D119121C 00023902
	v_addc_co_u32_e64 v29, s[18:19], v3, v29, s[18:19]         // 0000000043C4: D11C121D 004A3B03
	v_lshlrev_b64 v[28:29], 2, v[28:29]                        // 0000000043CC: D28F001C 00023882
	v_mov_b32_e32 v37, s29                                     // 0000000043D4: 7E4A021D
	v_add_co_u32_e64 v28, s[18:19], s28, v28                   // 0000000043D8: D119121C 0002381C
	v_addc_co_u32_e64 v29, s[18:19], v37, v29, s[18:19]        // 0000000043E0: D11C121D 004A3B25
	global_load_dword v28, v[28:29], off offset:896            // 0000000043E8: DC508380 1C7F001C
	s_waitcnt vmcnt(0)                                         // 0000000043F0: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v28                            // 0000000043F4: 7E38211C
	v_mul_f64 v[37:38], v[26:27], v[28:29]                     // 0000000043F8: D2810025 0002391A
	v_fma_f64 v[12:13], v[26:27], v[28:29], v[12:13]           // 000000004400: D1CC000C 0432391A
	v_add_f64 v[8:9], v[8:9], |v[37:38]|                       // 000000004408: D2800208 00024B08
	s_branch 65302                                             // 000000004410: BF82FF16 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x126c>
	s_or_b64 exec, exec, s[44:45]                              // 000000004414: 87FE2C7E
	s_or_b64 exec, exec, s[40:41]                              // 000000004418: 87FE287E
	v_lshlrev_b32_e32 v26, 3, v0                               // 00000000441C: 24340083
	v_lshl_add_u32 v1, v1, 8, v26                              // 000000004420: D1FD0001 04691101
	ds_write2st64_b64 v1, v[14:15], v[24:25] offset1:4         // 000000004428: D89E0400 00180E01
	ds_write2st64_b64 v1, v[20:21], v[22:23] offset0:8 offset1:12// 000000004430: D89E0C08 00161401
	ds_write2st64_b64 v1, v[16:17], v[18:19] offset0:16 offset1:20// 000000004438: D89E1410 00121001
	ds_write2st64_b64 v1, v[10:11], v[12:13] offset0:24 offset1:28// 000000004440: D89E1C18 000C0A01
	ds_write_b64 v1, v[8:9] offset:16384                       // 000000004448: D89A4000 00000801
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000004450: BF8C0070
	s_barrier                                                  // 000000004454: BF8A0000
	s_waitcnt lgkmcnt(0)                                       // 000000004458: BF8CC07F
	s_and_saveexec_b64 s[4:5], s[2:3]                          // 00000000445C: BE842002
	s_cbranch_execz 908                                        // 000000004460: BF88038C <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2494>
	v_lshlrev_b32_e32 v1, 3, v0                                // 000000004464: 24020083
	v_add_u32_e32 v1, 0x4000, v1                               // 000000004468: 680202FF 00004000
	ds_read2_b64 v[8:11], v1 offset1:32                        // 000000004470: D8EE2000 08000001
	s_mov_b32 s15, 0x3cd00000                                  // 000000004478: BE8F00FF 3CD00000
	s_mov_b32 s14, 0                                           // 000000004480: BE8E0080
	s_add_u32 s48, s34, s38                                    // 000000004484: 80302622
	s_addc_u32 s6, s35, 0                                      // 000000004488: 82068023
	s_waitcnt lgkmcnt(0)                                       // 00000000448C: BF8CC07F
	v_add_f64 v[8:9], v[8:9], 0                                // 000000004490: D2800008 00010108
	s_ashr_i32 s3, s23, 31                                     // 000000004498: 90039F17
	s_mov_b32 s2, s23                                          // 00000000449C: BE820017
	s_mul_i32 s7, s48, s3                                      // 0000000044A0: 92070330
	s_mul_hi_u32 s8, s48, s23                                  // 0000000044A4: 96081730
	s_add_i32 s33, s8, s7                                      // 0000000044A8: 81210708
	s_mul_i32 s6, s6, s23                                      // 0000000044AC: 92061706
	v_cmp_gt_u64_e32 vcc, s[2:3], v[2:3]                       // 0000000044B0: 7DD80402
	v_add_f64 v[12:13], v[8:9], v[10:11]                       // 0000000044B4: D280000C 00021508
	ds_read2_b64 v[8:11], v1 offset0:64 offset1:96             // 0000000044BC: D8EE6040 08000001
	s_mov_b64 s[10:11], 0                                      // 0000000044C4: BE8A0180
	s_add_i32 s33, s33, s6                                     // 0000000044C8: 81210621
	s_mul_i32 s48, s48, s23                                    // 0000000044CC: 92301730
	s_mov_b64 s[6:7], -1                                       // 0000000044D0: BE8601C1
	s_mov_b64 s[8:9], -1                                       // 0000000044D4: BE8801C1
	s_waitcnt lgkmcnt(0)                                       // 0000000044D8: BF8CC07F
	v_add_f64 v[8:9], v[12:13], v[8:9]                         // 0000000044DC: D2800008 0002110C
	v_add_f64 v[12:13], v[8:9], v[10:11]                       // 0000000044E4: D280000C 00021508
	ds_read2_b64 v[8:11], v1 offset0:128 offset1:160           // 0000000044EC: D8EEA080 08000001
	s_waitcnt lgkmcnt(0)                                       // 0000000044F4: BF8CC07F
	v_add_f64 v[8:9], v[12:13], v[8:9]                         // 0000000044F8: D2800008 0002110C
	v_add_f64 v[12:13], v[8:9], v[10:11]                       // 000000004500: D280000C 00021508
	ds_read2_b64 v[8:11], v1 offset0:192 offset1:224           // 000000004508: D8EEE0C0 08000001
	s_waitcnt lgkmcnt(0)                                       // 000000004510: BF8CC07F
	v_add_f64 v[8:9], v[12:13], v[8:9]                         // 000000004514: D2800008 0002110C
	v_cvt_f64_i32_e32 v[12:13], s22                            // 00000000451C: 7E180816
	v_mul_f64 v[12:13], v[12:13], s[14:15]                     // 000000004520: D281000C 00001D0C
	v_add_f64 v[8:9], v[8:9], v[10:11]                         // 000000004528: D2800008 00021508
	v_mul_f64 v[8:9], v[12:13], v[8:9]                         // 000000004530: D2810008 0002110C
	s_and_saveexec_b64 s[12:13], vcc                           // 000000004538: BE8C206A
	s_cbranch_execz 64                                         // 00000000453C: BF880040 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1840>
	v_lshlrev_b32_e32 v1, 3, v0                                // 000000004540: 24020083
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000004544: D8EE2000 0A000001
	s_mov_b32 s15, 0x3e700000                                  // 00000000454C: BE8F00FF 3E700000
	s_mov_b32 s8, 0xd2f1a9fc                                   // 000000004554: BE8800FF D2F1A9FC
	s_mov_b32 s9, 0x3f40624d                                   // 00000000455C: BE8900FF 3F40624D
	s_waitcnt lgkmcnt(0)                                       // 000000004564: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 000000004568: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004570: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000004578: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004580: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004584: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 00000000458C: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 000000004594: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 00000000459C: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000045A0: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000045A8: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 0000000045B0: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000045B8: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000045BC: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 0000000045C4: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 0000000045CC: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[14:15], v[8:9]             // 0000000045D4: D1CC000C 04201D0C
	s_mov_b32 s15, 0x36a00000                                  // 0000000045DC: BE8F00FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[14:15]                     // 0000000045E4: D280000C 00001D0C
	s_mov_b64 s[14:15], -1                                     // 0000000045EC: BE8E01C1
	v_cmp_ge_f64_e32 vcc, s[8:9], v[12:13]                     // 0000000045F0: 7CCC1808
	s_mov_b64 s[8:9], 0                                        // 0000000045F4: BE880180
	s_and_saveexec_b64 s[10:11], vcc                           // 0000000045F8: BE8A206A
	s_cbranch_execz 13                                         // 0000000045FC: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1834>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000004600: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 000000004604: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 000000004608: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 00000000460C: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000004610: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 000000004618: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 00000000461C: 32141414
	s_mov_b64 s[8:9], exec                                     // 000000004620: BE88017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 000000004624: 3816170C
	s_xor_b64 s[14:15], exec, -1                               // 000000004628: 888EC17E
	global_store_dword v[10:11], v1, off                       // 00000000462C: DC708000 007F010A
	s_or_b64 exec, exec, s[10:11]                              // 000000004634: 87FE0A7E
	s_orn2_b64 s[8:9], s[8:9], exec                            // 000000004638: 8A887E08
	s_and_b64 s[10:11], s[14:15], exec                         // 00000000463C: 868A7E0E
	s_or_b64 exec, exec, s[12:13]                              // 000000004640: 87FE0C7E
	v_add_co_u32_e32 v10, vcc, 32, v2                          // 000000004644: 321404A0
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 000000004648: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 00000000464C: 7DD81402
	s_and_saveexec_b64 s[12:13], vcc                           // 000000004650: BE8C206A
	s_cbranch_execz 69                                         // 000000004654: BF880045 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x196c>
	v_lshlrev_b32_e32 v1, 3, v0                                // 000000004658: 24020083
	v_add_u32_e32 v1, 0x800, v1                                // 00000000465C: 680202FF 00000800
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000004664: D8EE2000 0A000001
	s_mov_b32 s7, 0x3e700000                                   // 00000000466C: BE8700FF 3E700000
	s_mov_b32 s6, 0                                            // 000000004674: BE860080
	s_mov_b64 s[16:17], -1                                     // 000000004678: BE9001C1
	s_waitcnt lgkmcnt(0)                                       // 00000000467C: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 000000004680: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004688: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000004690: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004698: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 00000000469C: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000046A4: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 0000000046AC: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000046B4: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000046B8: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000046C0: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 0000000046C8: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000046D0: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000046D4: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 0000000046DC: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 0000000046E4: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[6:7], v[8:9]               // 0000000046EC: D1CC000C 04200D0C
	s_mov_b32 s7, 0x36a00000                                   // 0000000046F4: BE8700FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[6:7]                       // 0000000046FC: D280000C 00000D0C
	s_mov_b32 s6, 0xd2f1a9fc                                   // 000000004704: BE8600FF D2F1A9FC
	s_mov_b32 s7, 0x3f40624d                                   // 00000000470C: BE8700FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[6:7], v[12:13]                     // 000000004714: 7CCC1806
	s_mov_b64 s[6:7], 0                                        // 000000004718: BE860180
	s_and_saveexec_b64 s[14:15], vcc                           // 00000000471C: BE8E206A
	s_cbranch_execz 13                                         // 000000004720: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1958>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000004724: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 000000004728: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 00000000472C: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 000000004730: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000004734: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 00000000473C: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 000000004740: 32141414
	s_mov_b64 s[6:7], exec                                     // 000000004744: BE86017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 000000004748: 3816170C
	s_orn2_b64 s[16:17], s[10:11], exec                        // 00000000474C: 8A907E0A
	global_store_dword v[10:11], v1, off offset:128            // 000000004750: DC708080 007F010A
	s_or_b64 exec, exec, s[14:15]                              // 000000004758: 87FE0E7E
	s_andn2_b64 s[10:11], s[10:11], exec                       // 00000000475C: 898A7E0A
	s_and_b64 s[14:15], s[16:17], exec                         // 000000004760: 868E7E10
	s_orn2_b64 s[6:7], s[6:7], exec                            // 000000004764: 8A867E06
	s_or_b64 s[10:11], s[10:11], s[14:15]                      // 000000004768: 878A0E0A
	s_or_b64 exec, exec, s[12:13]                              // 00000000476C: 87FE0C7E
	v_add_co_u32_e32 v10, vcc, 64, v2                          // 000000004770: 321404C0
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 000000004774: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 000000004778: 7DD81402
	s_mov_b64 s[12:13], -1                                     // 00000000477C: BE8C01C1
	s_mov_b64 s[14:15], -1                                     // 000000004780: BE8E01C1
	s_and_saveexec_b64 s[16:17], vcc                           // 000000004784: BE90206A
	s_cbranch_execz 69                                         // 000000004788: BF880045 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1aa0>
	v_lshlrev_b32_e32 v1, 3, v0                                // 00000000478C: 24020083
	v_add_u32_e32 v1, 0x1000, v1                               // 000000004790: 680202FF 00001000
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000004798: D8EE2000 0A000001
	s_mov_b32 s15, 0x3e700000                                  // 0000000047A0: BE8F00FF 3E700000
	s_mov_b32 s14, 0                                           // 0000000047A8: BE8E0080
	s_mov_b64 s[34:35], -1                                     // 0000000047AC: BEA201C1
	s_waitcnt lgkmcnt(0)                                       // 0000000047B0: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 0000000047B4: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000047BC: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 0000000047C4: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000047CC: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000047D0: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000047D8: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 0000000047E0: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000047E8: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000047EC: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000047F4: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 0000000047FC: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004804: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004808: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 000000004810: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 000000004818: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[14:15], v[8:9]             // 000000004820: D1CC000C 04201D0C
	s_mov_b32 s15, 0x36a00000                                  // 000000004828: BE8F00FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[14:15]                     // 000000004830: D280000C 00001D0C
	s_mov_b32 s14, 0xd2f1a9fc                                  // 000000004838: BE8E00FF D2F1A9FC
	s_mov_b32 s15, 0x3f40624d                                  // 000000004840: BE8F00FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[14:15], v[12:13]                   // 000000004848: 7CCC180E
	s_mov_b64 s[14:15], 0                                      // 00000000484C: BE8E0180
	s_and_saveexec_b64 s[18:19], vcc                           // 000000004850: BE92206A
	s_cbranch_execz 13                                         // 000000004854: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1a8c>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000004858: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 00000000485C: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 000000004860: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 000000004864: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000004868: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 000000004870: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 000000004874: 32141414
	s_mov_b64 s[14:15], exec                                   // 000000004878: BE8E017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 00000000487C: 3816170C
	s_orn2_b64 s[34:35], s[10:11], exec                        // 000000004880: 8AA27E0A
	global_store_dword v[10:11], v1, off offset:256            // 000000004884: DC708100 007F010A
	s_or_b64 exec, exec, s[18:19]                              // 00000000488C: 87FE127E
	s_andn2_b64 s[10:11], s[10:11], exec                       // 000000004890: 898A7E0A
	s_and_b64 s[18:19], s[34:35], exec                         // 000000004894: 86927E22
	s_orn2_b64 s[14:15], s[14:15], exec                        // 000000004898: 8A8E7E0E
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 00000000489C: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 0000000048A0: 87FE107E
	v_add_co_u32_e32 v10, vcc, 0x60, v2                        // 0000000048A4: 321404FF 00000060
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 0000000048AC: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 0000000048B0: 7DD81402
	s_mov_b32 s18, 0                                           // 0000000048B4: BE920080
	s_and_saveexec_b64 s[16:17], vcc                           // 0000000048B8: BE90206A
	s_cbranch_execz 68                                         // 0000000048BC: BF880044 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1bd0>
	v_lshlrev_b32_e32 v1, 3, v0                                // 0000000048C0: 24020083
	v_add_u32_e32 v1, 0x1800, v1                               // 0000000048C4: 680202FF 00001800
	ds_read2_b64 v[10:13], v1 offset1:32                       // 0000000048CC: D8EE2000 0A000001
	s_mov_b32 s19, 0x3e700000                                  // 0000000048D4: BE9300FF 3E700000
	s_mov_b32 s12, 0xd2f1a9fc                                  // 0000000048DC: BE8C00FF D2F1A9FC
	s_mov_b32 s13, 0x3f40624d                                  // 0000000048E4: BE8D00FF 3F40624D
	s_mov_b64 s[34:35], -1                                     // 0000000048EC: BEA201C1
	s_waitcnt lgkmcnt(0)                                       // 0000000048F0: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 0000000048F4: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000048FC: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000004904: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 00000000490C: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004910: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004918: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 000000004920: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004928: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 00000000492C: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004934: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 00000000493C: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004944: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004948: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 000000004950: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 000000004958: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[18:19], v[8:9]             // 000000004960: D1CC000C 0420250C
	s_mov_b32 s19, 0x36a00000                                  // 000000004968: BE9300FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[18:19]                     // 000000004970: D280000C 0000250C
	v_cmp_ge_f64_e32 vcc, s[12:13], v[12:13]                   // 000000004978: 7CCC180C
	s_mov_b64 s[12:13], 0                                      // 00000000497C: BE8C0180
	s_and_saveexec_b64 s[18:19], vcc                           // 000000004980: BE92206A
	s_cbranch_execz 13                                         // 000000004984: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1bbc>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000004988: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 00000000498C: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 000000004990: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 000000004994: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000004998: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 0000000049A0: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 0000000049A4: 32141414
	s_mov_b64 s[12:13], exec                                   // 0000000049A8: BE8C017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 0000000049AC: 3816170C
	s_orn2_b64 s[34:35], s[10:11], exec                        // 0000000049B0: 8AA27E0A
	global_store_dword v[10:11], v1, off offset:384            // 0000000049B4: DC708180 007F010A
	s_or_b64 exec, exec, s[18:19]                              // 0000000049BC: 87FE127E
	s_andn2_b64 s[10:11], s[10:11], exec                       // 0000000049C0: 898A7E0A
	s_and_b64 s[18:19], s[34:35], exec                         // 0000000049C4: 86927E22
	s_orn2_b64 s[12:13], s[12:13], exec                        // 0000000049C8: 8A8C7E0C
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 0000000049CC: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 0000000049D0: 87FE107E
	v_add_co_u32_e32 v10, vcc, 0x80, v2                        // 0000000049D4: 321404FF 00000080
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 0000000049DC: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 0000000049E0: 7DD81402
	s_mov_b64 s[34:35], -1                                     // 0000000049E4: BEA201C1
	s_mov_b64 s[40:41], -1                                     // 0000000049E8: BEA801C1
	s_and_saveexec_b64 s[16:17], vcc                           // 0000000049EC: BE90206A
	s_cbranch_execz 69                                         // 0000000049F0: BF880045 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1d08>
	v_lshlrev_b32_e32 v1, 3, v0                                // 0000000049F4: 24020083
	v_add_u32_e32 v1, 0x2000, v1                               // 0000000049F8: 680202FF 00002000
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000004A00: D8EE2000 0A000001
	s_mov_b32 s19, 0x3e700000                                  // 000000004A08: BE9300FF 3E700000
	s_mov_b32 s18, 0                                           // 000000004A10: BE920080
	s_mov_b64 s[42:43], -1                                     // 000000004A14: BEAA01C1
	s_waitcnt lgkmcnt(0)                                       // 000000004A18: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 000000004A1C: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004A24: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000004A2C: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004A34: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004A38: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004A40: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 000000004A48: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004A50: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004A54: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004A5C: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 000000004A64: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004A6C: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004A70: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 000000004A78: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 000000004A80: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[18:19], v[8:9]             // 000000004A88: D1CC000C 0420250C
	s_mov_b32 s19, 0x36a00000                                  // 000000004A90: BE9300FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[18:19]                     // 000000004A98: D280000C 0000250C
	s_mov_b32 s18, 0xd2f1a9fc                                  // 000000004AA0: BE9200FF D2F1A9FC
	s_mov_b32 s19, 0x3f40624d                                  // 000000004AA8: BE9300FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[18:19], v[12:13]                   // 000000004AB0: 7CCC1812
	s_mov_b64 s[18:19], 0                                      // 000000004AB4: BE920180
	s_and_saveexec_b64 s[38:39], vcc                           // 000000004AB8: BEA6206A
	s_cbranch_execz 13                                         // 000000004ABC: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1cf4>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000004AC0: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 000000004AC4: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 000000004AC8: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 000000004ACC: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000004AD0: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 000000004AD8: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 000000004ADC: 32141414
	s_mov_b64 s[18:19], exec                                   // 000000004AE0: BE92017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 000000004AE4: 3816170C
	s_orn2_b64 s[42:43], s[10:11], exec                        // 000000004AE8: 8AAA7E0A
	global_store_dword v[10:11], v1, off offset:512            // 000000004AEC: DC708200 007F010A
	s_or_b64 exec, exec, s[38:39]                              // 000000004AF4: 87FE267E
	s_orn2_b64 s[40:41], s[18:19], exec                        // 000000004AF8: 8AA87E12
	s_andn2_b64 s[10:11], s[10:11], exec                       // 000000004AFC: 898A7E0A
	s_and_b64 s[18:19], s[42:43], exec                         // 000000004B00: 86927E2A
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 000000004B04: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 000000004B08: 87FE107E
	v_add_co_u32_e32 v10, vcc, 0xa0, v2                        // 000000004B0C: 321404FF 000000A0
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 000000004B14: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 000000004B18: 7DD81402
	s_mov_b32 s18, 0                                           // 000000004B1C: BE920080
	s_and_saveexec_b64 s[16:17], vcc                           // 000000004B20: BE90206A
	s_cbranch_execz 68                                         // 000000004B24: BF880044 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1e38>
	v_lshlrev_b32_e32 v1, 3, v0                                // 000000004B28: 24020083
	v_add_u32_e32 v1, 0x2800, v1                               // 000000004B2C: 680202FF 00002800
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000004B34: D8EE2000 0A000001
	s_mov_b32 s19, 0x3e700000                                  // 000000004B3C: BE9300FF 3E700000
	s_mov_b64 s[38:39], -1                                     // 000000004B44: BEA601C1
	s_waitcnt lgkmcnt(0)                                       // 000000004B48: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 000000004B4C: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004B54: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000004B5C: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004B64: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004B68: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004B70: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 000000004B78: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004B80: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004B84: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004B8C: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 000000004B94: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004B9C: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004BA0: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 000000004BA8: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 000000004BB0: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[18:19], v[8:9]             // 000000004BB8: D1CC000C 0420250C
	s_mov_b32 s19, 0x36a00000                                  // 000000004BC0: BE9300FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[18:19]                     // 000000004BC8: D280000C 0000250C
	s_mov_b32 s18, 0xd2f1a9fc                                  // 000000004BD0: BE9200FF D2F1A9FC
	s_mov_b32 s19, 0x3f40624d                                  // 000000004BD8: BE9300FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[18:19], v[12:13]                   // 000000004BE0: 7CCC1812
	s_mov_b64 s[18:19], 0                                      // 000000004BE4: BE920180
	s_and_saveexec_b64 s[34:35], vcc                           // 000000004BE8: BEA2206A
	s_cbranch_execz 13                                         // 000000004BEC: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1e24>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000004BF0: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 000000004BF4: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 000000004BF8: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 000000004BFC: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000004C00: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 000000004C08: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 000000004C0C: 32141414
	s_mov_b64 s[18:19], exec                                   // 000000004C10: BE92017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 000000004C14: 3816170C
	s_orn2_b64 s[38:39], s[10:11], exec                        // 000000004C18: 8AA67E0A
	global_store_dword v[10:11], v1, off offset:640            // 000000004C1C: DC708280 007F010A
	s_or_b64 exec, exec, s[34:35]                              // 000000004C24: 87FE227E
	s_orn2_b64 s[34:35], s[18:19], exec                        // 000000004C28: 8AA27E12
	s_andn2_b64 s[10:11], s[10:11], exec                       // 000000004C2C: 898A7E0A
	s_and_b64 s[18:19], s[38:39], exec                         // 000000004C30: 86927E26
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 000000004C34: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 000000004C38: 87FE107E
	v_add_co_u32_e32 v10, vcc, 0xc0, v2                        // 000000004C3C: 321404FF 000000C0
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 000000004C44: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 000000004C48: 7DD81402
	s_mov_b64 s[44:45], -1                                     // 000000004C4C: BEAC01C1
	s_mov_b64 s[46:47], -1                                     // 000000004C50: BEAE01C1
	s_and_saveexec_b64 s[16:17], vcc                           // 000000004C54: BE90206A
	s_cbranch_execz 69                                         // 000000004C58: BF880045 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1f70>
	v_lshlrev_b32_e32 v1, 3, v0                                // 000000004C5C: 24020083
	v_add_u32_e32 v1, 0x3000, v1                               // 000000004C60: 680202FF 00003000
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000004C68: D8EE2000 0A000001
	s_mov_b32 s19, 0x3e700000                                  // 000000004C70: BE9300FF 3E700000
	s_mov_b32 s18, 0                                           // 000000004C78: BE920080
	s_mov_b64 s[42:43], -1                                     // 000000004C7C: BEAA01C1
	s_waitcnt lgkmcnt(0)                                       // 000000004C80: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 000000004C84: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004C8C: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000004C94: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004C9C: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004CA0: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004CA8: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 000000004CB0: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004CB8: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004CBC: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004CC4: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 000000004CCC: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004CD4: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004CD8: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 000000004CE0: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 000000004CE8: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[18:19], v[8:9]             // 000000004CF0: D1CC000C 0420250C
	s_mov_b32 s19, 0x36a00000                                  // 000000004CF8: BE9300FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[18:19]                     // 000000004D00: D280000C 0000250C
	s_mov_b32 s18, 0xd2f1a9fc                                  // 000000004D08: BE9200FF D2F1A9FC
	s_mov_b32 s19, 0x3f40624d                                  // 000000004D10: BE9300FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[18:19], v[12:13]                   // 000000004D18: 7CCC1812
	s_mov_b64 s[18:19], 0                                      // 000000004D1C: BE920180
	s_and_saveexec_b64 s[38:39], vcc                           // 000000004D20: BEA6206A
	s_cbranch_execz 13                                         // 000000004D24: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1f5c>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000004D28: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 000000004D2C: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 000000004D30: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 000000004D34: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000004D38: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 000000004D40: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 000000004D44: 32141414
	s_mov_b64 s[18:19], exec                                   // 000000004D48: BE92017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 000000004D4C: 3816170C
	s_orn2_b64 s[42:43], s[10:11], exec                        // 000000004D50: 8AAA7E0A
	global_store_dword v[10:11], v1, off offset:768            // 000000004D54: DC708300 007F010A
	s_or_b64 exec, exec, s[38:39]                              // 000000004D5C: 87FE267E
	s_orn2_b64 s[46:47], s[18:19], exec                        // 000000004D60: 8AAE7E12
	s_andn2_b64 s[10:11], s[10:11], exec                       // 000000004D64: 898A7E0A
	s_and_b64 s[18:19], s[42:43], exec                         // 000000004D68: 86927E2A
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 000000004D6C: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 000000004D70: 87FE107E
	v_add_co_u32_e32 v10, vcc, 0xe0, v2                        // 000000004D74: 321404FF 000000E0
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 000000004D7C: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 000000004D80: 7DD81402
	s_mov_b32 s18, 0                                           // 000000004D84: BE920080
	s_and_saveexec_b64 s[16:17], vcc                           // 000000004D88: BE90206A
	s_cbranch_execz 68                                         // 000000004D8C: BF880044 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x20a0>
	v_lshlrev_b32_e32 v1, 3, v0                                // 000000004D90: 24020083
	v_add_u32_e32 v1, 0x3800, v1                               // 000000004D94: 680202FF 00003800
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000004D9C: D8EE2000 0A000001
	s_mov_b32 s19, 0x3e700000                                  // 000000004DA4: BE9300FF 3E700000
	s_mov_b64 s[42:43], -1                                     // 000000004DAC: BEAA01C1
	s_waitcnt lgkmcnt(0)                                       // 000000004DB0: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 000000004DB4: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004DBC: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000004DC4: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004DCC: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004DD0: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004DD8: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 000000004DE0: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004DE8: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004DEC: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000004DF4: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 000000004DFC: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000004E04: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000004E08: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 000000004E10: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 000000004E18: D1CC010C 0421E90A
	v_fma_f64 v[8:9], v[12:13], s[18:19], v[8:9]               // 000000004E20: D1CC0008 0420250C
	s_mov_b32 s19, 0x36a00000                                  // 000000004E28: BE9300FF 36A00000
	v_add_f64 v[8:9], v[8:9], s[18:19]                         // 000000004E30: D2800008 00002508
	s_mov_b32 s18, 0xd2f1a9fc                                  // 000000004E38: BE9200FF D2F1A9FC
	s_mov_b32 s19, 0x3f40624d                                  // 000000004E40: BE9300FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[18:19], v[8:9]                     // 000000004E48: 7CCC1012
	s_mov_b64 s[18:19], 0                                      // 000000004E4C: BE920180
	s_and_saveexec_b64 s[38:39], vcc                           // 000000004E50: BEA6206A
	s_cbranch_execz 13                                         // 000000004E54: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x208c>
	v_mov_b32_e32 v9, s33                                      // 000000004E58: 7E120221
	v_add_co_u32_e32 v8, vcc, s48, v2                          // 000000004E5C: 32100430
	v_addc_co_u32_e32 v9, vcc, v3, v9, vcc                     // 000000004E60: 38121303
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000004E64: 7E021F0A
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 000000004E68: D28F0008 00021082
	v_mov_b32_e32 v10, s21                                     // 000000004E70: 7E140215
	v_add_co_u32_e32 v8, vcc, s20, v8                          // 000000004E74: 32101014
	s_mov_b64 s[18:19], exec                                   // 000000004E78: BE92017E
	v_addc_co_u32_e32 v9, vcc, v10, v9, vcc                    // 000000004E7C: 3812130A
	s_orn2_b64 s[42:43], s[10:11], exec                        // 000000004E80: 8AAA7E0A
	global_store_dword v[8:9], v1, off offset:896              // 000000004E84: DC708380 007F0108
	s_or_b64 exec, exec, s[38:39]                              // 000000004E8C: 87FE267E
	s_orn2_b64 s[44:45], s[18:19], exec                        // 000000004E90: 8AAC7E12
	s_andn2_b64 s[10:11], s[10:11], exec                       // 000000004E94: 898A7E0A
	s_and_b64 s[18:19], s[42:43], exec                         // 000000004E98: 86927E2A
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 000000004E9C: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 000000004EA0: 87FE107E
	s_mov_b64 s[18:19], s[30:31]                               // 000000004EA4: BE92011E
	s_and_saveexec_b64 s[16:17], s[10:11]                      // 000000004EA8: BE90200A
	s_cbranch_execz 245                                        // 000000004EAC: BF8800F5 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2484>
	v_mov_b32_e32 v10, 0                                       // 000000004EB0: 7E140280
	v_mov_b32_e32 v11, 0                                       // 000000004EB4: 7E160280
	s_xor_b64 s[42:43], s[8:9], -1                             // 000000004EB8: 88AAC108
	s_xor_b64 s[38:39], s[6:7], -1                             // 000000004EBC: 88A6C106
	s_xor_b64 s[18:19], s[14:15], -1                           // 000000004EC0: 8892C10E
	s_xor_b64 s[14:15], s[12:13], -1                           // 000000004EC4: 888EC10C
	s_xor_b64 s[12:13], s[40:41], -1                           // 000000004EC8: 888CC128
	s_xor_b64 s[10:11], s[34:35], -1                           // 000000004ECC: 888AC122
	s_xor_b64 s[8:9], s[46:47], -1                             // 000000004ED0: 8888C12E
	s_xor_b64 s[6:7], s[44:45], -1                             // 000000004ED4: 8886C12C
	v_mov_b32_e32 v8, v10                                      // 000000004ED8: 7E10030A
	v_mov_b32_e32 v13, v11                                     // 000000004EDC: 7E1A030B
	v_mov_b32_e32 v15, v11                                     // 000000004EE0: 7E1E030B
	v_mov_b32_e32 v17, v11                                     // 000000004EE4: 7E22030B
	v_mov_b32_e32 v19, v11                                     // 000000004EE8: 7E26030B
	v_mov_b32_e32 v21, v11                                     // 000000004EEC: 7E2A030B
	v_mov_b32_e32 v23, v11                                     // 000000004EF0: 7E2E030B
	s_cmp_lt_i32 s22, 1                                        // 000000004EF4: BF048116
	v_mov_b32_e32 v9, v11                                      // 000000004EF8: 7E12030B
	v_mov_b32_e32 v12, v10                                     // 000000004EFC: 7E18030A
	v_mov_b32_e32 v14, v10                                     // 000000004F00: 7E1C030A
	v_mov_b32_e32 v16, v10                                     // 000000004F04: 7E20030A
	v_mov_b32_e32 v18, v10                                     // 000000004F08: 7E24030A
	v_mov_b32_e32 v20, v10                                     // 000000004F0C: 7E28030A
	v_mov_b32_e32 v22, v10                                     // 000000004F10: 7E2C030A
	s_cbranch_scc1 175                                         // 000000004F14: BF8500AF <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x23d4>
	s_ashr_i32 s37, s36, 31                                    // 000000004F18: 90259F24
	s_add_i32 s3, s36, s22                                     // 000000004F1C: 81031624
	s_lshl_b64 s[40:41], s[36:37], 2                           // 000000004F20: 8EA88224
	s_add_u32 s34, s24, s40                                    // 000000004F24: 80222818
	s_addc_u32 s35, s25, s41                                   // 000000004F28: 82232919
	v_mov_b32_e32 v22, 0                                       // 000000004F2C: 7E2C0280
	s_add_u32 s40, s26, s40                                    // 000000004F30: 8028281A
	v_mov_b32_e32 v23, 0                                       // 000000004F34: 7E2E0280
	v_mov_b32_e32 v20, v22                                     // 000000004F38: 7E280316
	v_mov_b32_e32 v18, v22                                     // 000000004F3C: 7E240316
	v_mov_b32_e32 v16, v22                                     // 000000004F40: 7E200316
	v_mov_b32_e32 v14, v22                                     // 000000004F44: 7E1C0316
	v_mov_b32_e32 v12, v22                                     // 000000004F48: 7E180316
	v_mov_b32_e32 v8, v22                                      // 000000004F4C: 7E100316
	v_mov_b32_e32 v10, v22                                     // 000000004F50: 7E140316
	s_addc_u32 s41, s27, s41                                   // 000000004F54: 8229291B
	v_mov_b32_e32 v21, v23                                     // 000000004F58: 7E2A0317
	v_mov_b32_e32 v19, v23                                     // 000000004F5C: 7E260317
	v_mov_b32_e32 v17, v23                                     // 000000004F60: 7E220317
	v_mov_b32_e32 v15, v23                                     // 000000004F64: 7E1E0317
	v_mov_b32_e32 v13, v23                                     // 000000004F68: 7E1A0317
	v_mov_b32_e32 v9, v23                                      // 000000004F6C: 7E120317
	v_mov_b32_e32 v11, v23                                     // 000000004F70: 7E160317
	s_branch 8                                                 // 000000004F74: BF820008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2198>
	s_or_b64 exec, exec, s[44:45]                              // 000000004F78: 87FE2C7E
	s_add_i32 s36, s36, 1                                      // 000000004F7C: 81248124
	s_add_u32 s34, s34, 4                                      // 000000004F80: 80228422
	s_addc_u32 s35, s35, 0                                     // 000000004F84: 82238023
	s_add_u32 s40, s40, 4                                      // 000000004F88: 80288428
	s_addc_u32 s41, s41, 0                                     // 000000004F8C: 82298029
	s_cmp_ge_i32 s36, s3                                       // 000000004F90: BF030324
	s_cbranch_scc1 143                                         // 000000004F94: BF85008F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x23d4>
	s_load_dword s22, s[40:41], 0x0                            // 000000004F98: C0020594 00000000
	s_load_dword s37, s[34:35], 0x0                            // 000000004FA0: C0020951 00000000
	v_mov_b32_e32 v1, s2                                       // 000000004FA8: 7E020202
	s_waitcnt lgkmcnt(0)                                       // 000000004FAC: BF8CC07F
	v_cvt_f64_f32_e32 v[24:25], s22                            // 000000004FB0: 7E302016
	v_mad_i64_i32 v[26:27], s[44:45], s37, v1, v[2:3]          // 000000004FB4: D1E92C1A 040A0225
	s_and_saveexec_b64 s[44:45], s[42:43]                      // 000000004FBC: BEAC202A
	s_cbranch_execnz 22                                        // 000000004FC0: BF890016 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x221c>
	s_or_b64 exec, exec, s[44:45]                              // 000000004FC4: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[38:39]                      // 000000004FC8: BEAC2026
	s_cbranch_execnz 33                                        // 000000004FCC: BF890021 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2254>
	s_or_b64 exec, exec, s[44:45]                              // 000000004FD0: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[18:19]                      // 000000004FD4: BEAC2012
	s_cbranch_execnz 44                                        // 000000004FD8: BF89002C <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x228c>
	s_or_b64 exec, exec, s[44:45]                              // 000000004FDC: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[14:15]                      // 000000004FE0: BEAC200E
	s_cbranch_execnz 55                                        // 000000004FE4: BF890037 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x22c4>
	s_or_b64 exec, exec, s[44:45]                              // 000000004FE8: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[12:13]                      // 000000004FEC: BEAC200C
	s_cbranch_execnz 66                                        // 000000004FF0: BF890042 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x22fc>
	s_or_b64 exec, exec, s[44:45]                              // 000000004FF4: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[10:11]                      // 000000004FF8: BEAC200A
	s_cbranch_execnz 77                                        // 000000004FFC: BF89004D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2334>
	s_or_b64 exec, exec, s[44:45]                              // 000000005000: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[8:9]                        // 000000005004: BEAC2008
	s_cbranch_execnz 88                                        // 000000005008: BF890058 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x236c>
	s_or_b64 exec, exec, s[44:45]                              // 00000000500C: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[6:7]                        // 000000005010: BEAC2006
	s_cbranch_execz 65496                                      // 000000005014: BF88FFD8 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2178>
	s_branch 98                                                // 000000005018: BF820062 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x23a4>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 00000000501C: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 000000005024: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000005028: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 00000000502C: 383A3B01
	global_load_dword v1, v[28:29], off                        // 000000005030: DC508000 017F001C
	s_waitcnt vmcnt(0)                                         // 000000005038: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 00000000503C: 7E382101
	v_fma_f64 v[22:23], v[24:25], v[28:29], v[22:23]           // 000000005040: D1CC0016 045A3918
	s_or_b64 exec, exec, s[44:45]                              // 000000005048: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[38:39]                      // 00000000504C: BEAC2026
	s_cbranch_execz 65503                                      // 000000005050: BF88FFDF <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x21d0>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 000000005054: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 00000000505C: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000005060: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 000000005064: 383A3B01
	global_load_dword v1, v[28:29], off offset:128             // 000000005068: DC508080 017F001C
	s_waitcnt vmcnt(0)                                         // 000000005070: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 000000005074: 7E382101
	v_fma_f64 v[20:21], v[24:25], v[28:29], v[20:21]           // 000000005078: D1CC0014 04523918
	s_or_b64 exec, exec, s[44:45]                              // 000000005080: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[18:19]                      // 000000005084: BEAC2012
	s_cbranch_execz 65492                                      // 000000005088: BF88FFD4 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x21dc>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 00000000508C: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 000000005094: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000005098: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 00000000509C: 383A3B01
	global_load_dword v1, v[28:29], off offset:256             // 0000000050A0: DC508100 017F001C
	s_waitcnt vmcnt(0)                                         // 0000000050A8: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 0000000050AC: 7E382101
	v_fma_f64 v[18:19], v[24:25], v[28:29], v[18:19]           // 0000000050B0: D1CC0012 044A3918
	s_or_b64 exec, exec, s[44:45]                              // 0000000050B8: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[14:15]                      // 0000000050BC: BEAC200E
	s_cbranch_execz 65481                                      // 0000000050C0: BF88FFC9 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x21e8>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 0000000050C4: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 0000000050CC: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 0000000050D0: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 0000000050D4: 383A3B01
	global_load_dword v1, v[28:29], off offset:384             // 0000000050D8: DC508180 017F001C
	s_waitcnt vmcnt(0)                                         // 0000000050E0: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 0000000050E4: 7E382101
	v_fma_f64 v[16:17], v[24:25], v[28:29], v[16:17]           // 0000000050E8: D1CC0010 04423918
	s_or_b64 exec, exec, s[44:45]                              // 0000000050F0: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[12:13]                      // 0000000050F4: BEAC200C
	s_cbranch_execz 65470                                      // 0000000050F8: BF88FFBE <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x21f4>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 0000000050FC: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 000000005104: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000005108: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 00000000510C: 383A3B01
	global_load_dword v1, v[28:29], off offset:512             // 000000005110: DC508200 017F001C
	s_waitcnt vmcnt(0)                                         // 000000005118: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 00000000511C: 7E382101
	v_fma_f64 v[14:15], v[24:25], v[28:29], v[14:15]           // 000000005120: D1CC000E 043A3918
	s_or_b64 exec, exec, s[44:45]                              // 000000005128: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[10:11]                      // 00000000512C: BEAC200A
	s_cbranch_execz 65459                                      // 000000005130: BF88FFB3 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2200>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 000000005134: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 00000000513C: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000005140: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 000000005144: 383A3B01
	global_load_dword v1, v[28:29], off offset:640             // 000000005148: DC508280 017F001C
	s_waitcnt vmcnt(0)                                         // 000000005150: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 000000005154: 7E382101
	v_fma_f64 v[12:13], v[24:25], v[28:29], v[12:13]           // 000000005158: D1CC000C 04323918
	s_or_b64 exec, exec, s[44:45]                              // 000000005160: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[8:9]                        // 000000005164: BEAC2008
	s_cbranch_execz 65448                                      // 000000005168: BF88FFA8 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x220c>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 00000000516C: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 000000005174: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000005178: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 00000000517C: 383A3B01
	global_load_dword v1, v[28:29], off offset:768             // 000000005180: DC508300 017F001C
	s_waitcnt vmcnt(0)                                         // 000000005188: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 00000000518C: 7E382101
	v_fma_f64 v[8:9], v[24:25], v[28:29], v[8:9]               // 000000005190: D1CC0008 04223918
	s_or_b64 exec, exec, s[44:45]                              // 000000005198: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[6:7]                        // 00000000519C: BEAC2006
	s_cbranch_execz 65397                                      // 0000000051A0: BF88FF75 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2178>
	v_lshlrev_b64 v[26:27], 2, v[26:27]                        // 0000000051A4: D28F001A 00023482
	v_mov_b32_e32 v1, s29                                      // 0000000051AC: 7E02021D
	v_add_co_u32_e32 v26, vcc, s28, v26                        // 0000000051B0: 3234341C
	v_addc_co_u32_e32 v27, vcc, v1, v27, vcc                   // 0000000051B4: 38363701
	global_load_dword v1, v[26:27], off offset:896             // 0000000051B8: DC508380 017F001A
	s_waitcnt vmcnt(0)                                         // 0000000051C0: BF8C0F70
	v_cvt_f64_f32_e32 v[26:27], v1                             // 0000000051C4: 7E342101
	v_fma_f64 v[10:11], v[24:25], v[26:27], v[10:11]           // 0000000051C8: D1CC000A 042A3518
	s_branch 65385                                             // 0000000051D0: BF82FF69 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2178>
	v_mov_b32_e32 v1, s33                                      // 0000000051D4: 7E020221
	v_add_co_u32_e32 v24, vcc, s48, v2                         // 0000000051D8: 32300430
	v_addc_co_u32_e32 v25, vcc, v1, v3, vcc                    // 0000000051DC: 38320701
	s_and_saveexec_b64 s[2:3], s[42:43]                        // 0000000051E0: BE82202A
	s_cbranch_execnz 487                                       // 0000000051E4: BF8901E7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b84>
	s_or_b64 exec, exec, s[2:3]                                // 0000000051E8: 87FE027E
	s_and_saveexec_b64 s[2:3], s[38:39]                        // 0000000051EC: BE822026
	s_cbranch_execnz 495                                       // 0000000051F0: BF8901EF <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2bb0>
	s_or_b64 exec, exec, s[2:3]                                // 0000000051F4: 87FE027E
	s_and_saveexec_b64 s[2:3], s[18:19]                        // 0000000051F8: BE822012
	s_cbranch_execnz 503                                       // 0000000051FC: BF8901F7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2bdc>
	s_or_b64 exec, exec, s[2:3]                                // 000000005200: 87FE027E
	s_and_saveexec_b64 s[2:3], s[14:15]                        // 000000005204: BE82200E
	s_cbranch_execnz 511                                       // 000000005208: BF8901FF <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2c08>
	s_or_b64 exec, exec, s[2:3]                                // 00000000520C: 87FE027E
	s_and_saveexec_b64 s[2:3], s[12:13]                        // 000000005210: BE82200C
	s_cbranch_execnz 519                                       // 000000005214: BF890207 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2c34>
	s_or_b64 exec, exec, s[2:3]                                // 000000005218: 87FE027E
	s_and_saveexec_b64 s[2:3], s[10:11]                        // 00000000521C: BE82200A
	s_cbranch_execnz 527                                       // 000000005220: BF89020F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2c60>
	s_or_b64 exec, exec, s[2:3]                                // 000000005224: 87FE027E
	s_and_saveexec_b64 s[2:3], s[8:9]                          // 000000005228: BE822008
	s_cbranch_execz 8                                          // 00000000522C: BF880008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2450>
	v_cvt_f32_f64_e32 v1, v[8:9]                               // 000000005230: 7E021F08
	v_lshlrev_b64 v[8:9], 2, v[24:25]                          // 000000005234: D28F0008 00023082
	v_mov_b32_e32 v12, s21                                     // 00000000523C: 7E180215
	v_add_co_u32_e32 v8, vcc, s20, v8                          // 000000005240: 32101014
	v_addc_co_u32_e32 v9, vcc, v12, v9, vcc                    // 000000005244: 3812130C
	global_store_dword v[8:9], v1, off offset:768              // 000000005248: DC708300 007F0108
	s_or_b64 exec, exec, s[2:3]                                // 000000005250: 87FE027E
	s_mov_b64 s[2:3], s[30:31]                                 // 000000005254: BE82011E
	s_and_saveexec_b64 s[8:9], s[6:7]                          // 000000005258: BE882006
	s_xor_b64 s[6:7], exec, s[8:9]                             // 00000000525C: 8886087E
	v_cvt_f32_f64_e32 v9, v[10:11]                             // 000000005260: 7E121F0A
	v_add_co_u32_e32 v12, vcc, 0xe0, v24                       // 000000005264: 321830FF 000000E0
	v_addc_co_u32_e32 v13, vcc, 0, v25, vcc                    // 00000000526C: 381A3280
	s_or_b64 s[2:3], s[30:31], exec                            // 000000005270: 87827E1E
	s_or_b64 exec, exec, s[6:7]                                // 000000005274: 87FE067E
	s_andn2_b64 s[6:7], s[30:31], exec                         // 000000005278: 89867E1E
	s_and_b64 s[2:3], s[2:3], exec                             // 00000000527C: 86827E02
	s_or_b64 s[18:19], s[6:7], s[2:3]                          // 000000005280: 87920206
	s_or_b64 exec, exec, s[16:17]                              // 000000005284: 87FE107E
	s_andn2_b64 s[2:3], s[30:31], exec                         // 000000005288: 89827E1E
	s_and_b64 s[6:7], s[18:19], exec                           // 00000000528C: 86867E12
	s_or_b64 s[30:31], s[2:3], s[6:7]                          // 000000005290: 879E0602
	s_or_b64 exec, exec, s[4:5]                                // 000000005294: 87FE047E
	s_branch 430                                               // 000000005298: BF8201AE <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b54>
	s_waitcnt vmcnt(0)                                         // 00000000529C: BF8C0F70
	v_cmp_gt_i32_e32 vcc, v7, v6                               // 0000000052A0: 7D880D07
	v_mov_b32_e32 v9, 0                                        // 0000000052A4: 7E120280
	v_mov_b32_e32 v8, 0                                        // 0000000052A8: 7E100280
	v_mov_b32_e32 v14, 0                                       // 0000000052AC: 7E1C0280
	v_mov_b32_e32 v15, 0                                       // 0000000052B0: 7E1E0280
	v_mov_b32_e32 v16, 0                                       // 0000000052B4: 7E200280
	v_mov_b32_e32 v17, 0                                       // 0000000052B8: 7E220280
	v_mov_b32_e32 v18, 0                                       // 0000000052BC: 7E240280
	v_mov_b32_e32 v19, 0                                       // 0000000052C0: 7E260280
	s_and_saveexec_b64 s[18:19], vcc                           // 0000000052C4: BE92206A
	s_cbranch_execz 281                                        // 0000000052C8: BF880119 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2930>
	v_add_co_u32_e32 v8, vcc, 32, v2                           // 0000000052CC: 321004A0
	s_ashr_i32 s35, s23, 31                                    // 0000000052D0: 90239F17
	s_mov_b32 s34, s23                                         // 0000000052D4: BEA20017
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000052D8: 38120680
	v_cmp_gt_u64_e64 s[4:5], s[34:35], v[8:9]                  // 0000000052DC: D0EC0004 00021022
	v_add_co_u32_e32 v8, vcc, 64, v2                           // 0000000052E4: 321004C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000052E8: 38120680
	v_cmp_gt_u64_e64 s[6:7], s[34:35], v[8:9]                  // 0000000052EC: D0EC0006 00021022
	v_add_co_u32_e32 v8, vcc, 0x60, v2                         // 0000000052F4: 321004FF 00000060
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000052FC: 38120680
	v_cmp_gt_u64_e64 s[8:9], s[34:35], v[8:9]                  // 000000005300: D0EC0008 00021022
	v_add_co_u32_e32 v8, vcc, 0x80, v2                         // 000000005308: 321004FF 00000080
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005310: 38120680
	v_cmp_gt_u64_e64 s[10:11], s[34:35], v[8:9]                // 000000005314: D0EC000A 00021022
	v_add_co_u32_e32 v8, vcc, 0xa0, v2                         // 00000000531C: 321004FF 000000A0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005324: 38120680
	v_cmp_gt_u64_e64 s[12:13], s[34:35], v[8:9]                // 000000005328: D0EC000C 00021022
	v_add_co_u32_e32 v8, vcc, 0xc0, v2                         // 000000005330: 321004FF 000000C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005338: 38120680
	v_cmp_gt_u64_e64 s[14:15], s[34:35], v[8:9]                // 00000000533C: D0EC000E 00021022
	v_add_co_u32_e32 v8, vcc, 0xe0, v2                         // 000000005344: 321004FF 000000E0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 00000000534C: 38120680
	v_cmp_gt_u64_e64 s[2:3], s[34:35], v[2:3]                  // 000000005350: D0EC0002 00020422
	v_cmp_gt_u64_e32 vcc, s[34:35], v[8:9]                     // 000000005358: 7DD81022
	s_mov_b64 s[36:37], 0                                      // 00000000535C: BEA40180
	v_mov_b32_e32 v19, 0                                       // 000000005360: 7E260280
	v_mov_b32_e32 v18, 0                                       // 000000005364: 7E240280
	v_mov_b32_e32 v17, 0                                       // 000000005368: 7E220280
	v_mov_b32_e32 v16, 0                                       // 00000000536C: 7E200280
	v_mov_b32_e32 v15, 0                                       // 000000005370: 7E1E0280
	v_mov_b32_e32 v14, 0                                       // 000000005374: 7E1C0280
	v_mov_b32_e32 v8, 0                                        // 000000005378: 7E100280
	v_mov_b32_e32 v9, 0                                        // 00000000537C: 7E120280
	s_branch 8                                                 // 000000005380: BF820008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x25a4>
	s_or_b64 exec, exec, s[40:41]                              // 000000005384: 87FE287E
	s_or_b64 exec, exec, s[38:39]                              // 000000005388: 87FE267E
	v_add_u32_e32 v6, v1, v6                                   // 00000000538C: 680C0D01
	v_cmp_ge_i32_e64 s[16:17], v6, v7                          // 000000005390: D0C60010 00020F06
	s_or_b64 s[36:37], s[16:17], s[36:37]                      // 000000005398: 87A42410
	s_andn2_b64 exec, exec, s[36:37]                           // 00000000539C: 89FE247E
	s_cbranch_execz 226                                        // 0000000053A0: BF8800E2 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x292c>
	v_sub_u32_e32 v10, v7, v6                                  // 0000000053A4: 6A140D07
	v_min_i32_e32 v1, 32, v10                                  // 0000000053A8: 180214A0
	v_cmp_lt_i32_e64 s[16:17], v0, v1                          // 0000000053AC: D0C10010 00020300
	s_waitcnt vmcnt(1)                                         // 0000000053B4: BF8C0F71
	v_mov_b32_e32 v12, 0                                       // 0000000053B8: 7E180280
	s_waitcnt vmcnt(0)                                         // 0000000053BC: BF8C0F70
	v_mov_b32_e32 v13, 0                                       // 0000000053C0: 7E1A0280
	s_and_saveexec_b64 s[38:39], s[16:17]                      // 0000000053C4: BEA62010
	s_cbranch_execz 18                                         // 0000000053C8: BF880012 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2614>
	v_add_u32_e32 v11, v6, v0                                  // 0000000053CC: 68160106
	v_ashrrev_i32_e32 v12, 31, v11                             // 0000000053D0: 2218169F
	v_lshlrev_b64 v[20:21], 2, v[11:12]                        // 0000000053D4: D28F0014 00021682
	v_mov_b32_e32 v12, s25                                     // 0000000053DC: 7E180219
	v_add_co_u32_e64 v11, s[16:17], s24, v20                   // 0000000053E0: D119100B 00022818
	v_addc_co_u32_e64 v12, s[16:17], v12, v21, s[16:17]        // 0000000053E8: D11C100C 00422B0C
	global_load_dword v12, v[11:12], off                       // 0000000053F0: DC508000 0C7F000B
	v_mov_b32_e32 v11, s27                                     // 0000000053F8: 7E16021B
	v_add_co_u32_e64 v20, s[16:17], s26, v20                   // 0000000053FC: D1191014 0002281A
	v_addc_co_u32_e64 v21, s[16:17], v11, v21, s[16:17]        // 000000005404: D11C1015 00422B0B
	global_load_dword v13, v[20:21], off                       // 00000000540C: DC508000 0D7F0014
	s_or_b64 exec, exec, s[38:39]                              // 000000005414: 87FE267E
	v_cmp_lt_i32_e64 s[16:17], 0, v10                          // 000000005418: D0C10010 00021480
	s_and_saveexec_b64 s[38:39], s[16:17]                      // 000000005420: BEA62010
	s_cbranch_execz 65496                                      // 000000005424: BF88FFD8 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2588>
	v_mbcnt_lo_u32_b32 v10, -1, 0                              // 000000005428: D28C000A 000100C1
	v_mbcnt_hi_u32_b32 v10, -1, v10                            // 000000005430: D28D000A 000214C1
	s_mov_b32 s22, 0                                           // 000000005438: BE960080
	v_and_b32_e32 v20, 32, v10                                 // 00000000543C: 262814A0
	v_max_i32_e32 v21, 1, v1                                   // 000000005440: 1A2A0281
	s_mov_b64 s[40:41], 0                                      // 000000005444: BEA80180
	s_branch 7                                                 // 000000005448: BF820007 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2668>
	s_or_b64 exec, exec, s[42:43]                              // 00000000544C: 87FE2A7E
	s_add_i32 s22, s22, 1                                      // 000000005450: 81168116
	v_cmp_eq_u32_e64 s[16:17], s22, v21                        // 000000005454: D0CA0010 00022A16
	s_or_b64 s[40:41], s[16:17], s[40:41]                      // 00000000545C: 87A82810
	s_andn2_b64 exec, exec, s[40:41]                           // 000000005460: 89FE287E
	s_cbranch_execz 65479                                      // 000000005464: BF88FFC7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2584>
	v_or_b32_e32 v10, s22, v20                                 // 000000005468: 28142816
	v_lshlrev_b32_e32 v10, 2, v10                              // 00000000546C: 24141482
	s_waitcnt vmcnt(1)                                         // 000000005470: BF8C0F71
	ds_bpermute_b32 v11, v10, v12                              // 000000005474: D87E0000 0B000C0A
	s_waitcnt vmcnt(0) lgkmcnt(1)                              // 00000000547C: BF8C0170
	ds_bpermute_b32 v22, v10, v13                              // 000000005480: D87E0000 16000D0A
	s_waitcnt lgkmcnt(1)                                       // 000000005488: BF8CC17F
	v_mad_i64_i32 v[10:11], s[16:17], v11, s34, 0              // 00000000548C: D1E9100A 0200450B
	s_and_saveexec_b64 s[42:43], s[2:3]                        // 000000005494: BEAA2002
	s_cbranch_execnz 22                                        // 000000005498: BF890016 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26f4>
	s_or_b64 exec, exec, s[42:43]                              // 00000000549C: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[4:5]                        // 0000000054A0: BEAA2004
	s_cbranch_execnz 37                                        // 0000000054A4: BF890025 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x273c>
	s_or_b64 exec, exec, s[42:43]                              // 0000000054A8: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[6:7]                        // 0000000054AC: BEAA2006
	s_cbranch_execnz 52                                        // 0000000054B0: BF890034 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2784>
	s_or_b64 exec, exec, s[42:43]                              // 0000000054B4: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[8:9]                        // 0000000054B8: BEAA2008
	s_cbranch_execnz 67                                        // 0000000054BC: BF890043 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x27cc>
	s_or_b64 exec, exec, s[42:43]                              // 0000000054C0: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[10:11]                      // 0000000054C4: BEAA200A
	s_cbranch_execnz 82                                        // 0000000054C8: BF890052 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2814>
	s_or_b64 exec, exec, s[42:43]                              // 0000000054CC: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[12:13]                      // 0000000054D0: BEAA200C
	s_cbranch_execnz 97                                        // 0000000054D4: BF890061 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x285c>
	s_or_b64 exec, exec, s[42:43]                              // 0000000054D8: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[14:15]                      // 0000000054DC: BEAA200E
	s_cbranch_execnz 112                                       // 0000000054E0: BF890070 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x28a4>
	s_or_b64 exec, exec, s[42:43]                              // 0000000054E4: 87FE2A7E
	s_and_saveexec_b64 s[42:43], vcc                           // 0000000054E8: BEAA206A
	s_cbranch_execz 65495                                      // 0000000054EC: BF88FFD7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x264c>
	s_branch 126                                               // 0000000054F0: BF82007E <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x28ec>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 0000000054F4: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 0000000054FC: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 000000005504: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 00000000550C: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 000000005510: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 000000005518: D11C1018 00423119
	global_load_dword v23, v[23:24], off                       // 000000005520: DC508000 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005528: BF8C0070
	v_fmac_f32_e32 v19, v23, v22                               // 00000000552C: 76262D17
	s_or_b64 exec, exec, s[42:43]                              // 000000005530: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[4:5]                        // 000000005534: BEAA2004
	s_cbranch_execz 65499                                      // 000000005538: BF88FFDB <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26a8>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 00000000553C: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 000000005544: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 00000000554C: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 000000005554: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 000000005558: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 000000005560: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:128            // 000000005568: DC508080 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005570: BF8C0070
	v_fmac_f32_e32 v18, v23, v22                               // 000000005574: 76242D17
	s_or_b64 exec, exec, s[42:43]                              // 000000005578: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[6:7]                        // 00000000557C: BEAA2006
	s_cbranch_execz 65484                                      // 000000005580: BF88FFCC <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26b4>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 000000005584: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 00000000558C: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 000000005594: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 00000000559C: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 0000000055A0: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 0000000055A8: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:256            // 0000000055B0: DC508100 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000055B8: BF8C0070
	v_fmac_f32_e32 v17, v23, v22                               // 0000000055BC: 76222D17
	s_or_b64 exec, exec, s[42:43]                              // 0000000055C0: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[8:9]                        // 0000000055C4: BEAA2008
	s_cbranch_execz 65469                                      // 0000000055C8: BF88FFBD <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26c0>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 0000000055CC: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 0000000055D4: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 0000000055DC: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 0000000055E4: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 0000000055E8: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 0000000055F0: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:384            // 0000000055F8: DC508180 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005600: BF8C0070
	v_fmac_f32_e32 v16, v23, v22                               // 000000005604: 76202D17
	s_or_b64 exec, exec, s[42:43]                              // 000000005608: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[10:11]                      // 00000000560C: BEAA200A
	s_cbranch_execz 65454                                      // 000000005610: BF88FFAE <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26cc>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 000000005614: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 00000000561C: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 000000005624: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 00000000562C: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 000000005630: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 000000005638: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:512            // 000000005640: DC508200 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005648: BF8C0070
	v_fmac_f32_e32 v15, v23, v22                               // 00000000564C: 761E2D17
	s_or_b64 exec, exec, s[42:43]                              // 000000005650: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[12:13]                      // 000000005654: BEAA200C
	s_cbranch_execz 65439                                      // 000000005658: BF88FF9F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26d8>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 00000000565C: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 000000005664: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 00000000566C: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 000000005674: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 000000005678: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 000000005680: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:640            // 000000005688: DC508280 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005690: BF8C0070
	v_fmac_f32_e32 v14, v23, v22                               // 000000005694: 761C2D17
	s_or_b64 exec, exec, s[42:43]                              // 000000005698: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[14:15]                      // 00000000569C: BEAA200E
	s_cbranch_execz 65424                                      // 0000000056A0: BF88FF90 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26e4>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 0000000056A4: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 0000000056AC: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 0000000056B4: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 0000000056BC: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 0000000056C0: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 0000000056C8: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:768            // 0000000056D0: DC508300 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000056D8: BF8C0070
	v_fmac_f32_e32 v8, v23, v22                                // 0000000056DC: 76102D17
	s_or_b64 exec, exec, s[42:43]                              // 0000000056E0: 87FE2A7E
	s_and_saveexec_b64 s[42:43], vcc                           // 0000000056E4: BEAA206A
	s_cbranch_execz 65368                                      // 0000000056E8: BF88FF58 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x264c>
	v_add_co_u32_e64 v10, s[16:17], v10, v2                    // 0000000056EC: D119100A 0002050A
	v_addc_co_u32_e64 v11, s[16:17], v11, v3, s[16:17]         // 0000000056F4: D11C100B 0042070B
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 0000000056FC: D28F000A 00021482
	v_mov_b32_e32 v23, s29                                     // 000000005704: 7E2E021D
	v_add_co_u32_e64 v10, s[16:17], s28, v10                   // 000000005708: D119100A 0002141C
	v_addc_co_u32_e64 v11, s[16:17], v23, v11, s[16:17]        // 000000005710: D11C100B 00421717
	global_load_dword v10, v[10:11], off offset:896            // 000000005718: DC508380 0A7F000A
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005720: BF8C0070
	v_fmac_f32_e32 v9, v10, v22                                // 000000005724: 76122D0A
	s_branch 65352                                             // 000000005728: BF82FF48 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x264c>
	s_or_b64 exec, exec, s[36:37]                              // 00000000572C: 87FE247E
	s_or_b64 exec, exec, s[18:19]                              // 000000005730: 87FE127E
	s_and_saveexec_b64 s[2:3], s[0:1]                          // 000000005734: BE822000
	s_cbranch_execz 133                                        // 000000005738: BF880085 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b50>
	s_ashr_i32 s1, s23, 31                                     // 00000000573C: 90019F17
	v_mul_lo_u32 v5, v5, s23                                   // 000000005740: D2850005 00002F05
	v_mul_lo_u32 v6, v4, s1                                    // 000000005748: D2850006 00000304
	v_mad_u64_u32 v[0:1], s[4:5], v4, s23, 0                   // 000000005750: D1E80400 02002F04
	s_mov_b32 s0, s23                                          // 000000005758: BE800017
	v_cmp_gt_u64_e32 vcc, s[0:1], v[2:3]                       // 00000000575C: 7DD80400
	v_add3_u32 v4, v1, v6, v5                                  // 000000005760: D1FF0004 04160D01
	s_and_saveexec_b64 s[4:5], vcc                             // 000000005768: BE84206A
	s_cbranch_execz 9                                          // 00000000576C: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2994>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 000000005770: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 000000005774: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 000000005778: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 000000005780: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 000000005784: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 000000005788: 380C0D01
	global_store_dword v[5:6], v19, off                        // 00000000578C: DC708000 007F1305
	s_or_b64 exec, exec, s[4:5]                                // 000000005794: 87FE047E
	v_add_co_u32_e32 v5, vcc, 32, v2                           // 000000005798: 320A04A0
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 00000000579C: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 0000000057A0: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 0000000057A4: BE84206A
	s_cbranch_execz 9                                          // 0000000057A8: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x29d0>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 0000000057AC: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 0000000057B0: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 0000000057B4: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 0000000057BC: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 0000000057C0: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 0000000057C4: 380C0D01
	global_store_dword v[5:6], v18, off offset:128             // 0000000057C8: DC708080 007F1205
	s_or_b64 exec, exec, s[4:5]                                // 0000000057D0: 87FE047E
	v_add_co_u32_e32 v5, vcc, 64, v2                           // 0000000057D4: 320A04C0
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 0000000057D8: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 0000000057DC: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 0000000057E0: BE84206A
	s_cbranch_execz 9                                          // 0000000057E4: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2a0c>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 0000000057E8: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 0000000057EC: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 0000000057F0: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 0000000057F8: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 0000000057FC: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 000000005800: 380C0D01
	global_store_dword v[5:6], v17, off offset:256             // 000000005804: DC708100 007F1105
	s_or_b64 exec, exec, s[4:5]                                // 00000000580C: 87FE047E
	v_add_co_u32_e32 v5, vcc, 0x60, v2                         // 000000005810: 320A04FF 00000060
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 000000005818: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 00000000581C: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 000000005820: BE84206A
	s_cbranch_execz 9                                          // 000000005824: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2a4c>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 000000005828: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 00000000582C: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 000000005830: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 000000005838: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 00000000583C: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 000000005840: 380C0D01
	global_store_dword v[5:6], v16, off offset:384             // 000000005844: DC708180 007F1005
	s_or_b64 exec, exec, s[4:5]                                // 00000000584C: 87FE047E
	v_add_co_u32_e32 v5, vcc, 0x80, v2                         // 000000005850: 320A04FF 00000080
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 000000005858: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 00000000585C: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 000000005860: BE84206A
	s_cbranch_execz 9                                          // 000000005864: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2a8c>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 000000005868: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 00000000586C: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 000000005870: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 000000005878: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 00000000587C: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 000000005880: 380C0D01
	global_store_dword v[5:6], v15, off offset:512             // 000000005884: DC708200 007F0F05
	s_or_b64 exec, exec, s[4:5]                                // 00000000588C: 87FE047E
	v_add_co_u32_e32 v5, vcc, 0xa0, v2                         // 000000005890: 320A04FF 000000A0
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 000000005898: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 00000000589C: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 0000000058A0: BE84206A
	s_cbranch_execz 9                                          // 0000000058A4: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2acc>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 0000000058A8: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 0000000058AC: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 0000000058B0: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 0000000058B8: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 0000000058BC: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 0000000058C0: 380C0D01
	global_store_dword v[5:6], v14, off offset:640             // 0000000058C4: DC708280 007F0E05
	s_or_b64 exec, exec, s[4:5]                                // 0000000058CC: 87FE047E
	v_add_co_u32_e32 v5, vcc, 0xc0, v2                         // 0000000058D0: 320A04FF 000000C0
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 0000000058D8: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 0000000058DC: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 0000000058E0: BE84206A
	s_cbranch_execz 9                                          // 0000000058E4: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b0c>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 0000000058E8: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 0000000058EC: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 0000000058F0: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 0000000058F8: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 0000000058FC: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 000000005900: 380C0D01
	global_store_dword v[5:6], v8, off offset:768              // 000000005904: DC708300 007F0805
	s_or_b64 exec, exec, s[4:5]                                // 00000000590C: 87FE047E
	v_add_co_u32_e32 v1, vcc, 0xe0, v2                         // 000000005910: 320204FF 000000E0
	v_addc_co_u32_e32 v2, vcc, 0, v3, vcc                      // 000000005918: 38040680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[1:2]                       // 00000000591C: 7DD80200
	s_mov_b64 s[0:1], s[30:31]                                 // 000000005920: BE80011E
	s_and_saveexec_b64 s[4:5], vcc                             // 000000005924: BE84206A
	s_cbranch_execz 5                                          // 000000005928: BF880005 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b40>
	s_waitcnt vmcnt(1)                                         // 00000000592C: BF8C0F71
	v_add_co_u32_e32 v12, vcc, v0, v1                          // 000000005930: 32180300
	s_waitcnt vmcnt(0)                                         // 000000005934: BF8C0F70
	v_addc_co_u32_e32 v13, vcc, v4, v2, vcc                    // 000000005938: 381A0504
	s_or_b64 s[0:1], s[30:31], exec                            // 00000000593C: 87807E1E
	s_or_b64 exec, exec, s[4:5]                                // 000000005940: 87FE047E
	s_andn2_b64 s[4:5], s[30:31], exec                         // 000000005944: 89847E1E
	s_and_b64 s[0:1], s[0:1], exec                             // 000000005948: 86807E00
	s_or_b64 s[30:31], s[4:5], s[0:1]                          // 00000000594C: 879E0004
	s_or_b64 exec, exec, s[2:3]                                // 000000005950: 87FE027E
	s_and_saveexec_b64 s[0:1], s[30:31]                        // 000000005954: BE80201E
	s_cbranch_execnz 1                                         // 000000005958: BF890001 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b60>
	s_endpgm                                                   // 00000000595C: BF810000
	s_waitcnt vmcnt(0)                                         // 000000005960: BF8C0F70
	v_lshlrev_b64 v[0:1], 2, v[12:13]                          // 000000005964: D28F0000 00021882
	v_mov_b32_e32 v2, s21                                      // 00000000596C: 7E040215
	v_add_co_u32_e32 v0, vcc, s20, v0                          // 000000005970: 32000014
	v_addc_co_u32_e32 v1, vcc, v2, v1, vcc                     // 000000005974: 38020302
	global_store_dword v[0:1], v9, off                         // 000000005978: DC708000 007F0900
	s_endpgm                                                   // 000000005980: BF810000
	v_cvt_f32_f64_e32 v1, v[22:23]                             // 000000005984: 7E021F16
	v_lshlrev_b64 v[22:23], 2, v[24:25]                        // 000000005988: D28F0016 00023082
	v_mov_b32_e32 v26, s21                                     // 000000005990: 7E340215
	v_add_co_u32_e32 v22, vcc, s20, v22                        // 000000005994: 322C2C14
	v_addc_co_u32_e32 v23, vcc, v26, v23, vcc                  // 000000005998: 382E2F1A
	global_store_dword v[22:23], v1, off                       // 00000000599C: DC708000 007F0116
	s_or_b64 exec, exec, s[2:3]                                // 0000000059A4: 87FE027E
	s_and_saveexec_b64 s[2:3], s[38:39]                        // 0000000059A8: BE822026
	s_cbranch_execz 65041                                      // 0000000059AC: BF88FE11 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x23f4>
	v_cvt_f32_f64_e32 v1, v[20:21]                             // 0000000059B0: 7E021F14
	v_lshlrev_b64 v[20:21], 2, v[24:25]                        // 0000000059B4: D28F0014 00023082
	v_mov_b32_e32 v22, s21                                     // 0000000059BC: 7E2C0215
	v_add_co_u32_e32 v20, vcc, s20, v20                        // 0000000059C0: 32282814
	v_addc_co_u32_e32 v21, vcc, v22, v21, vcc                  // 0000000059C4: 382A2B16
	global_store_dword v[20:21], v1, off offset:128            // 0000000059C8: DC708080 007F0114
	s_or_b64 exec, exec, s[2:3]                                // 0000000059D0: 87FE027E
	s_and_saveexec_b64 s[2:3], s[18:19]                        // 0000000059D4: BE822012
	s_cbranch_execz 65033                                      // 0000000059D8: BF88FE09 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2400>
	v_cvt_f32_f64_e32 v1, v[18:19]                             // 0000000059DC: 7E021F12
	v_lshlrev_b64 v[18:19], 2, v[24:25]                        // 0000000059E0: D28F0012 00023082
	v_mov_b32_e32 v20, s21                                     // 0000000059E8: 7E280215
	v_add_co_u32_e32 v18, vcc, s20, v18                        // 0000000059EC: 32242414
	v_addc_co_u32_e32 v19, vcc, v20, v19, vcc                  // 0000000059F0: 38262714
	global_store_dword v[18:19], v1, off offset:256            // 0000000059F4: DC708100 007F0112
	s_or_b64 exec, exec, s[2:3]                                // 0000000059FC: 87FE027E
	s_and_saveexec_b64 s[2:3], s[14:15]                        // 000000005A00: BE82200E
	s_cbranch_execz 65025                                      // 000000005A04: BF88FE01 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x240c>
	v_cvt_f32_f64_e32 v1, v[16:17]                             // 000000005A08: 7E021F10
	v_lshlrev_b64 v[16:17], 2, v[24:25]                        // 000000005A0C: D28F0010 00023082
	v_mov_b32_e32 v18, s21                                     // 000000005A14: 7E240215
	v_add_co_u32_e32 v16, vcc, s20, v16                        // 000000005A18: 32202014
	v_addc_co_u32_e32 v17, vcc, v18, v17, vcc                  // 000000005A1C: 38222312
	global_store_dword v[16:17], v1, off offset:384            // 000000005A20: DC708180 007F0110
	s_or_b64 exec, exec, s[2:3]                                // 000000005A28: 87FE027E
	s_and_saveexec_b64 s[2:3], s[12:13]                        // 000000005A2C: BE82200C
	s_cbranch_execz 65017                                      // 000000005A30: BF88FDF9 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2418>
	v_cvt_f32_f64_e32 v1, v[14:15]                             // 000000005A34: 7E021F0E
	v_lshlrev_b64 v[14:15], 2, v[24:25]                        // 000000005A38: D28F000E 00023082
	v_mov_b32_e32 v16, s21                                     // 000000005A40: 7E200215
	v_add_co_u32_e32 v14, vcc, s20, v14                        // 000000005A44: 321C1C14
	v_addc_co_u32_e32 v15, vcc, v16, v15, vcc                  // 000000005A48: 381E1F10
	global_store_dword v[14:15], v1, off offset:512            // 000000005A4C: DC708200 007F010E
	s_or_b64 exec, exec, s[2:3]                                // 000000005A54: 87FE027E
	s_and_saveexec_b64 s[2:3], s[10:11]                        // 000000005A58: BE82200A
	s_cbranch_execz 65009                                      // 000000005A5C: BF88FDF1 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2424>
	v_cvt_f32_f64_e32 v1, v[12:13]                             // 000000005A60: 7E021F0C
	v_lshlrev_b64 v[12:13], 2, v[24:25]                        // 000000005A64: D28F000C 00023082
	v_mov_b32_e32 v14, s21                                     // 000000005A6C: 7E1C0215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000005A70: 32181814
	v_addc_co_u32_e32 v13, vcc, v14, v13, vcc                  // 000000005A74: 381A1B0E
	global_store_dword v[12:13], v1, off offset:640            // 000000005A78: DC708280 007F010C
	s_or_b64 exec, exec, s[2:3]                                // 000000005A80: 87FE027E
	s_and_saveexec_b64 s[2:3], s[8:9]                          // 000000005A84: BE822008
	s_cbranch_execnz 65001                                     // 000000005A88: BF89FDE9 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2430>
	s_branch 65008                                             // 000000005A8C: BF82FDF0 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2450>
		...

0000000000005b00 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf>:
	s_load_dwordx2 s[0:1], s[4:5], 0x0                         // 000000005B00: C0060002 00000000
	s_mov_b32 s3, 0                                            // 000000005B08: BE830080
	s_mov_b32 s2, s7                                           // 000000005B0C: BE820007
	s_mov_b32 s7, s3                                           // 000000005B10: BE870003
	s_lshl_b64 s[6:7], s[6:7], 3                               // 000000005B14: 8E868306
	v_mov_b32_e32 v2, s7                                       // 000000005B18: 7E040207
	v_add_co_u32_e32 v6, vcc, s6, v1                           // 000000005B1C: 320C0206
	v_addc_co_u32_e32 v7, vcc, 0, v2, vcc                      // 000000005B20: 380E0480
	s_waitcnt lgkmcnt(0)                                       // 000000005B24: BF8CC07F
	s_ashr_i32 s7, s0, 31                                      // 000000005B28: 90079F00
	s_mov_b32 s6, s0                                           // 000000005B2C: BE860000
	v_cmp_gt_u64_e32 vcc, s[6:7], v[6:7]                       // 000000005B30: 7DD80C06
	s_and_saveexec_b64 s[6:7], vcc                             // 000000005B34: BE86206A
	s_cbranch_execz 353                                        // 000000005B38: BF880161 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x5c0>
	s_load_dwordx2 s[12:13], s[4:5], 0x8                       // 000000005B3C: C0060302 00000008
	s_load_dwordx2 s[10:11], s[4:5], 0x10                      // 000000005B44: C0060282 00000010
	s_load_dwordx2 s[8:9], s[4:5], 0x18                        // 000000005B4C: C0060202 00000018
	s_load_dwordx2 s[6:7], s[4:5], 0x20                        // 000000005B54: C0060182 00000020
	v_lshlrev_b64 v[1:2], 2, v[6:7]                            // 000000005B5C: D28F0001 00020C82
	s_waitcnt lgkmcnt(0)                                       // 000000005B64: BF8CC07F
	v_mov_b32_e32 v3, s13                                      // 000000005B68: 7E06020D
	v_add_co_u32_e32 v1, vcc, s12, v1                          // 000000005B6C: 3202020C
	v_addc_co_u32_e32 v2, vcc, v3, v2, vcc                     // 000000005B70: 38040503
	global_load_dwordx2 v[8:9], v[1:2], off                    // 000000005B74: DC548000 087F0001
	s_lshl_b64 s[2:3], s[2:3], 6                               // 000000005B7C: 8E828602
	v_mov_b32_e32 v1, s3                                       // 000000005B80: 7E020203
	v_add_co_u32_e32 v4, vcc, s2, v0                           // 000000005B84: 32080002
	v_addc_co_u32_e32 v5, vcc, 0, v1, vcc                      // 000000005B88: 380A0280
	s_waitcnt vmcnt(0)                                         // 000000005B8C: BF8C0F70
	v_sub_u32_e32 v0, v9, v8                                   // 000000005B90: 6A001109
	v_cmp_gt_i32_e32 vcc, 4, v0                                // 000000005B94: 7D880084
	s_and_saveexec_b64 s[12:13], vcc                           // 000000005B98: BE8C206A
	s_xor_b64 s[12:13], exec, s[12:13]                         // 000000005B9C: 888C0C7E
	s_ashr_i32 s3, s1, 31                                      // 000000005BA0: 90039F01
	s_mov_b32 s2, s1                                           // 000000005BA4: BE820001
	s_or_saveexec_b64 s[12:13], s[12:13]                       // 000000005BA8: BE8C210C
	s_load_dwordx2 s[4:5], s[4:5], 0x28                        // 000000005BAC: C0060102 00000028
	v_mov_b32_e32 v0, s2                                       // 000000005BB4: 7E000202
	v_mov_b32_e32 v21, 0                                       // 000000005BB8: 7E2A0280
	v_mov_b32_e32 v1, s3                                       // 000000005BBC: 7E020203
	v_mov_b32_e32 v20, 0                                       // 000000005BC0: 7E280280
	s_xor_b64 exec, exec, s[12:13]                             // 000000005BC4: 88FE0C7E
	s_cbranch_execz 185                                        // 000000005BC8: BF8800B9 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x3b0>
	s_ashr_i32 s15, s1, 31                                     // 000000005BCC: 900F9F01
	s_mov_b32 s14, s1                                          // 000000005BD0: BE8E0001
	v_add_co_u32_e64 v0, s[0:1], 32, v4                        // 000000005BD4: D1190000 000208A0
	v_addc_co_u32_e64 v1, s[0:1], 0, v5, s[0:1]                // 000000005BDC: D11C0001 00020A80
	v_cmp_gt_u64_e64 s[0:1], s[14:15], v[0:1]                  // 000000005BE4: D0EC0000 0002000E
	v_ashrrev_i32_e32 v1, 31, v8                               // 000000005BEC: 2202109F
	v_mov_b32_e32 v0, v8                                       // 000000005BF0: 7E000308
	v_cmp_gt_u64_e32 vcc, s[14:15], v[4:5]                     // 000000005BF4: 7DD8080E
	v_lshlrev_b64 v[10:11], 2, v[0:1]                          // 000000005BF8: D28F000A 00020082
	v_sub_u32_e32 v8, 0, v8                                    // 000000005C00: 6A101080
	s_mov_b64 s[16:17], 0                                      // 000000005C04: BE900180
	v_mov_b32_e32 v20, 0                                       // 000000005C08: 7E280280
	s_mov_b64 s[18:19], s[8:9]                                 // 000000005C0C: BE920108
	s_mov_b64 s[20:21], s[10:11]                               // 000000005C10: BE94010A
	v_mov_b32_e32 v21, 0                                       // 000000005C14: 7E2A0280
	s_branch 26                                                // 000000005C18: BF82001A <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x184>
	s_or_b64 exec, exec, s[22:23]                              // 000000005C1C: 87FE167E
	s_waitcnt vmcnt(0)                                         // 000000005C20: BF8C0F70
	v_fma_f32 v12, v0, v22, v21                                // 000000005C24: D1CB000C 04562D00
	v_fma_f32 v0, v0, v26, v20                                 // 000000005C2C: D1CB0000 04523500
	s_add_u32 s20, s20, 16                                     // 000000005C34: 80149014
	v_fmac_f32_e32 v12, v1, v24                                // 000000005C38: 76183101
	v_fmac_f32_e32 v0, v1, v28                                 // 000000005C3C: 76003901
	s_addc_u32 s21, s21, 0                                     // 000000005C40: 82158015
	v_add_u32_e32 v8, -4, v8                                   // 000000005C44: 681010C4
	v_fmac_f32_e32 v12, v2, v23                                // 000000005C48: 76182F02
	v_fmac_f32_e32 v0, v2, v27                                 // 000000005C4C: 76003702
	v_add_u32_e32 v1, v9, v8                                   // 000000005C50: 68021109
	s_add_u32 s18, s18, 16                                     // 000000005C54: 80129012
	v_fmac_f32_e32 v12, v3, v25                                // 000000005C58: 76183303
	v_fmac_f32_e32 v0, v3, v29                                 // 000000005C5C: 76003B03
	s_addc_u32 s19, s19, 0                                     // 000000005C60: 82138013
	v_cmp_gt_i32_e64 s[2:3], 4, v1                             // 000000005C64: D0C40002 00020284
	v_cndmask_b32_e32 v21, v21, v12, vcc                       // 000000005C6C: 002A1915
	s_or_b64 s[16:17], s[2:3], s[16:17]                        // 000000005C70: 87901002
	v_cndmask_b32_e64 v20, v20, v0, s[0:1]                     // 000000005C74: D1000014 00020114
	s_andn2_b64 exec, exec, s[16:17]                           // 000000005C7C: 89FE107E
	s_cbranch_execz 135                                        // 000000005C80: BF880087 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x3a0>
	v_mov_b32_e32 v1, s21                                      // 000000005C84: 7E020215
	v_add_co_u32_e64 v0, s[2:3], s20, v10                      // 000000005C88: D1190200 00021414
	v_addc_co_u32_e64 v1, s[2:3], v1, v11, s[2:3]              // 000000005C90: D11C0201 000A1701
	global_load_dwordx4 v[22:25], v[0:1], off                  // 000000005C98: DC5C8000 167F0000
	v_mov_b32_e32 v1, s19                                      // 000000005CA0: 7E020213
	v_add_co_u32_e64 v0, s[2:3], s18, v10                      // 000000005CA4: D1190200 00021412
	v_addc_co_u32_e64 v1, s[2:3], v1, v11, s[2:3]              // 000000005CAC: D11C0201 000A1701
	global_load_dwordx4 v[0:3], v[0:1], off                    // 000000005CB4: DC5C8000 007F0000
	s_waitcnt vmcnt(1)                                         // 000000005CBC: BF8C0F71
	v_mad_i64_i32 v[18:19], s[2:3], v22, s14, 0                // 000000005CC0: D1E90212 02001D16
	v_mad_i64_i32 v[16:17], s[2:3], v23, s14, 0                // 000000005CC8: D1E90210 02001D17
	v_mad_i64_i32 v[14:15], s[2:3], v24, s14, 0                // 000000005CD0: D1E9020E 02001D18
	v_mad_i64_i32 v[12:13], s[2:3], v25, s14, 0                // 000000005CD8: D1E9020C 02001D19
	v_mov_b32_e32 v22, 0                                       // 000000005CE0: 7E2C0280
	v_mov_b32_e32 v24, 0                                       // 000000005CE4: 7E300280
	v_mov_b32_e32 v23, 0                                       // 000000005CE8: 7E2E0280
	v_mov_b32_e32 v25, 0                                       // 000000005CEC: 7E320280
	s_and_saveexec_b64 s[22:23], vcc                           // 000000005CF0: BE96206A
	s_cbranch_execz 49                                         // 000000005CF4: BF880031 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x2bc>
	v_add_co_u32_e64 v22, s[2:3], v4, v18                      // 000000005CF8: D1190216 00022504
	v_addc_co_u32_e64 v23, s[2:3], v5, v19, s[2:3]             // 000000005D00: D11C0217 000A2705
	v_lshlrev_b64 v[22:23], 2, v[22:23]                        // 000000005D08: D28F0016 00022C82
	v_mov_b32_e32 v24, s7                                      // 000000005D10: 7E300207
	v_add_co_u32_e64 v26, s[2:3], s6, v22                      // 000000005D14: D119021A 00022C06
	v_addc_co_u32_e64 v27, s[2:3], v24, v23, s[2:3]            // 000000005D1C: D11C021B 000A2F18
	v_add_co_u32_e64 v22, s[2:3], v4, v16                      // 000000005D24: D1190216 00022104
	v_addc_co_u32_e64 v23, s[2:3], v5, v17, s[2:3]             // 000000005D2C: D11C0217 000A2305
	v_lshlrev_b64 v[22:23], 2, v[22:23]                        // 000000005D34: D28F0016 00022C82
	v_add_co_u32_e64 v28, s[2:3], s6, v22                      // 000000005D3C: D119021C 00022C06
	v_addc_co_u32_e64 v29, s[2:3], v24, v23, s[2:3]            // 000000005D44: D11C021D 000A2F18
	v_add_co_u32_e64 v22, s[2:3], v4, v14                      // 000000005D4C: D1190216 00021D04
	v_addc_co_u32_e64 v23, s[2:3], v5, v15, s[2:3]             // 000000005D54: D11C0217 000A1F05
	v_lshlrev_b64 v[22:23], 2, v[22:23]                        // 000000005D5C: D28F0016 00022C82
	v_add_co_u32_e64 v30, s[2:3], s6, v22                      // 000000005D64: D119021E 00022C06
	v_addc_co_u32_e64 v31, s[2:3], v24, v23, s[2:3]            // 000000005D6C: D11C021F 000A2F18
	v_add_co_u32_e64 v22, s[2:3], v4, v12                      // 000000005D74: D1190216 00021904
	v_addc_co_u32_e64 v23, s[2:3], v5, v13, s[2:3]             // 000000005D7C: D11C0217 000A1B05
	v_lshlrev_b64 v[22:23], 2, v[22:23]                        // 000000005D84: D28F0016 00022C82
	v_add_co_u32_e64 v32, s[2:3], s6, v22                      // 000000005D8C: D1190220 00022C06
	v_addc_co_u32_e64 v33, s[2:3], v24, v23, s[2:3]            // 000000005D94: D11C0221 000A2F18
	global_load_dword v22, v[26:27], off                       // 000000005D9C: DC508000 167F001A
	global_load_dword v24, v[28:29], off                       // 000000005DA4: DC508000 187F001C
	global_load_dword v23, v[30:31], off                       // 000000005DAC: DC508000 177F001E
	global_load_dword v25, v[32:33], off                       // 000000005DB4: DC508000 197F0020
	s_or_b64 exec, exec, s[22:23]                              // 000000005DBC: 87FE167E
	v_mov_b32_e32 v26, 0                                       // 000000005DC0: 7E340280
	v_mov_b32_e32 v28, 0                                       // 000000005DC4: 7E380280
	v_mov_b32_e32 v27, 0                                       // 000000005DC8: 7E360280
	v_mov_b32_e32 v29, 0                                       // 000000005DCC: 7E3A0280
	s_and_saveexec_b64 s[22:23], s[0:1]                        // 000000005DD0: BE962000
	s_cbranch_execz 65425                                      // 000000005DD4: BF88FF91 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x11c>
	v_add_co_u32_e64 v18, s[2:3], v4, v18                      // 000000005DD8: D1190212 00022504
	v_addc_co_u32_e64 v19, s[2:3], v5, v19, s[2:3]             // 000000005DE0: D11C0213 000A2705
	v_lshlrev_b64 v[18:19], 2, v[18:19]                        // 000000005DE8: D28F0012 00022482
	v_mov_b32_e32 v26, s7                                      // 000000005DF0: 7E340207
	v_add_co_u32_e64 v18, s[2:3], s6, v18                      // 000000005DF4: D1190212 00022406
	v_addc_co_u32_e64 v19, s[2:3], v26, v19, s[2:3]            // 000000005DFC: D11C0213 000A271A
	v_add_co_u32_e64 v16, s[2:3], v4, v16                      // 000000005E04: D1190210 00022104
	v_addc_co_u32_e64 v17, s[2:3], v5, v17, s[2:3]             // 000000005E0C: D11C0211 000A2305
	v_lshlrev_b64 v[16:17], 2, v[16:17]                        // 000000005E14: D28F0010 00022082
	v_add_co_u32_e64 v16, s[2:3], s6, v16                      // 000000005E1C: D1190210 00022006
	v_addc_co_u32_e64 v17, s[2:3], v26, v17, s[2:3]            // 000000005E24: D11C0211 000A231A
	v_add_co_u32_e64 v14, s[2:3], v4, v14                      // 000000005E2C: D119020E 00021D04
	v_addc_co_u32_e64 v15, s[2:3], v5, v15, s[2:3]             // 000000005E34: D11C020F 000A1F05
	v_lshlrev_b64 v[14:15], 2, v[14:15]                        // 000000005E3C: D28F000E 00021C82
	v_add_co_u32_e64 v14, s[2:3], s6, v14                      // 000000005E44: D119020E 00021C06
	v_addc_co_u32_e64 v15, s[2:3], v26, v15, s[2:3]            // 000000005E4C: D11C020F 000A1F1A
	v_add_co_u32_e64 v12, s[2:3], v4, v12                      // 000000005E54: D119020C 00021904
	v_addc_co_u32_e64 v13, s[2:3], v5, v13, s[2:3]             // 000000005E5C: D11C020D 000A1B05
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000005E64: D28F000C 00021882
	v_add_co_u32_e64 v12, s[2:3], s6, v12                      // 000000005E6C: D119020C 00021806
	v_addc_co_u32_e64 v13, s[2:3], v26, v13, s[2:3]            // 000000005E74: D11C020D 000A1B1A
	global_load_dword v26, v[18:19], off offset:128            // 000000005E7C: DC508080 1A7F0012
	global_load_dword v28, v[16:17], off offset:128            // 000000005E84: DC508080 1C7F0010
	global_load_dword v27, v[14:15], off offset:128            // 000000005E8C: DC508080 1B7F000E
	global_load_dword v29, v[12:13], off offset:128            // 000000005E94: DC508080 1D7F000C
	s_branch 65375                                             // 000000005E9C: BF82FF5F <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x11c>
	s_or_b64 exec, exec, s[16:17]                              // 000000005EA0: 87FE107E
	v_mov_b32_e32 v0, s14                                      // 000000005EA4: 7E00020E
	v_sub_u32_e32 v8, 0, v8                                    // 000000005EA8: 6A101080
	v_mov_b32_e32 v1, s15                                      // 000000005EAC: 7E02020F
	s_or_b64 exec, exec, s[12:13]                              // 000000005EB0: 87FE0C7E
	v_cmp_lt_i32_e32 vcc, v8, v9                               // 000000005EB4: 7D821308
	s_and_saveexec_b64 s[12:13], vcc                           // 000000005EB8: BE8C206A
	s_cbranch_execz 90                                         // 000000005EBC: BF88005A <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x528>
	v_add_co_u32_e64 v2, s[0:1], 32, v4                        // 000000005EC0: D1190002 000208A0
	v_addc_co_u32_e64 v3, s[0:1], 0, v5, s[0:1]                // 000000005EC8: D11C0003 00020A80
	v_cmp_lt_u64_e64 s[0:1], v[2:3], v[0:1]                    // 000000005ED0: D0E90000 00020102
	v_ashrrev_i32_e32 v3, 31, v8                               // 000000005ED8: 2206109F
	v_mov_b32_e32 v2, v8                                       // 000000005EDC: 7E040308
	v_lshlrev_b64 v[10:11], 2, v[2:3]                          // 000000005EE0: D28F000A 00020482
	v_mov_b32_e32 v3, s11                                      // 000000005EE8: 7E06020B
	v_add_co_u32_e64 v2, s[2:3], s10, v10                      // 000000005EEC: D1190202 0002140A
	v_addc_co_u32_e64 v3, s[2:3], v3, v11, s[2:3]              // 000000005EF4: D11C0203 000A1703
	v_cmp_lt_u64_e32 vcc, v[4:5], v[0:1]                       // 000000005EFC: 7DD20104
	v_mov_b32_e32 v12, s9                                      // 000000005F00: 7E180209
	v_add_co_u32_e64 v10, s[2:3], s8, v10                      // 000000005F04: D119020A 00021408
	v_addc_co_u32_e64 v11, s[2:3], v12, v11, s[2:3]            // 000000005F0C: D11C020B 000A170C
	s_mov_b64 s[8:9], 0                                        // 000000005F14: BE880180
	s_branch 15                                                // 000000005F18: BF82000F <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x458>
	s_or_b64 exec, exec, s[10:11]                              // 000000005F1C: 87FE0A7E
	v_add_co_u32_e64 v2, s[2:3], 4, v2                         // 000000005F20: D1190202 00020484
	v_add_u32_e32 v8, 1, v8                                    // 000000005F28: 68101081
	v_addc_co_u32_e64 v3, s[2:3], 0, v3, s[2:3]                // 000000005F2C: D11C0203 000A0680
	v_cmp_ge_i32_e64 s[2:3], v8, v9                            // 000000005F34: D0C60002 00021308
	s_or_b64 s[8:9], s[2:3], s[8:9]                            // 000000005F3C: 87880802
	v_add_co_u32_e64 v10, s[2:3], 4, v10                       // 000000005F40: D119020A 00021484
	v_addc_co_u32_e64 v11, s[2:3], 0, v11, s[2:3]              // 000000005F48: D11C020B 000A1680
	s_andn2_b64 exec, exec, s[8:9]                             // 000000005F50: 89FE087E
	s_cbranch_execz 51                                         // 000000005F54: BF880033 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x524>
	global_load_dword v12, v[2:3], off                         // 000000005F58: DC508000 0C7F0002
	s_waitcnt vmcnt(1)                                         // 000000005F60: BF8C0F71
	global_load_dword v14, v[10:11], off                       // 000000005F64: DC508000 0E7F000A
	s_waitcnt vmcnt(1)                                         // 000000005F6C: BF8C0F71
	v_ashrrev_i32_e32 v13, 31, v12                             // 000000005F70: 221A189F
	v_mul_lo_u32 v15, v12, v1                                  // 000000005F74: D285000F 0002030C
	v_mul_lo_u32 v16, v13, v0                                  // 000000005F7C: D2850010 0002010D
	v_mad_u64_u32 v[12:13], s[2:3], v12, v0, 0                 // 000000005F84: D1E8020C 0202010C
	v_add3_u32 v13, v13, v15, v16                              // 000000005F8C: D1FF000D 04421F0D
	s_and_saveexec_b64 s[10:11], vcc                           // 000000005F94: BE8A206A
	s_cbranch_execz 15                                         // 000000005F98: BF88000F <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x4d8>
	v_add_co_u32_e64 v15, s[2:3], v4, v12                      // 000000005F9C: D119020F 00021904
	v_addc_co_u32_e64 v16, s[2:3], v5, v13, s[2:3]             // 000000005FA4: D11C0210 000A1B05
	v_lshlrev_b64 v[15:16], 2, v[15:16]                        // 000000005FAC: D28F000F 00021E82
	v_mov_b32_e32 v17, s7                                      // 000000005FB4: 7E220207
	v_add_co_u32_e64 v15, s[2:3], s6, v15                      // 000000005FB8: D119020F 00021E06
	v_addc_co_u32_e64 v16, s[2:3], v17, v16, s[2:3]            // 000000005FC0: D11C0210 000A2111
	global_load_dword v15, v[15:16], off                       // 000000005FC8: DC508000 0F7F000F
	s_waitcnt vmcnt(0)                                         // 000000005FD0: BF8C0F70
	v_fmac_f32_e32 v21, v14, v15                               // 000000005FD4: 762A1F0E
	s_or_b64 exec, exec, s[10:11]                              // 000000005FD8: 87FE0A7E
	s_and_saveexec_b64 s[10:11], s[0:1]                        // 000000005FDC: BE8A2000
	s_cbranch_execz 65486                                      // 000000005FE0: BF88FFCE <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x41c>
	v_add_co_u32_e64 v12, s[2:3], v4, v12                      // 000000005FE4: D119020C 00021904
	v_addc_co_u32_e64 v13, s[2:3], v5, v13, s[2:3]             // 000000005FEC: D11C020D 000A1B05
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000005FF4: D28F000C 00021882
	v_mov_b32_e32 v15, s7                                      // 000000005FFC: 7E1E0207
	v_add_co_u32_e64 v12, s[2:3], s6, v12                      // 000000006000: D119020C 00021806
	v_addc_co_u32_e64 v13, s[2:3], v15, v13, s[2:3]            // 000000006008: D11C020D 000A1B0F
	global_load_dword v12, v[12:13], off offset:128            // 000000006010: DC508080 0C7F000C
	s_waitcnt vmcnt(0)                                         // 000000006018: BF8C0F70
	v_fmac_f32_e32 v20, v14, v12                               // 00000000601C: 7628190E
	s_branch 65470                                             // 000000006020: BF82FFBE <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x41c>
	s_or_b64 exec, exec, s[8:9]                                // 000000006024: 87FE087E
	s_or_b64 exec, exec, s[12:13]                              // 000000006028: 87FE0C7E
	v_mul_lo_u32 v7, v7, v0                                    // 00000000602C: D2850007 00020107
	v_mul_lo_u32 v8, v6, v1                                    // 000000006034: D2850008 00020306
	v_mad_u64_u32 v[2:3], s[0:1], v6, v0, 0                    // 00000000603C: D1E80002 02020106
	v_cmp_lt_u64_e32 vcc, v[4:5], v[0:1]                       // 000000006044: 7DD20104
	v_add3_u32 v3, v3, v8, v7                                  // 000000006048: D1FF0003 041E1103
	s_and_saveexec_b64 s[0:1], vcc                             // 000000006050: BE80206A
	s_cbranch_execz 10                                         // 000000006054: BF88000A <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x580>
	v_add_co_u32_e32 v6, vcc, v4, v2                           // 000000006058: 320C0504
	v_addc_co_u32_e32 v7, vcc, v5, v3, vcc                     // 00000000605C: 380E0705
	v_lshlrev_b64 v[6:7], 2, v[6:7]                            // 000000006060: D28F0006 00020C82
	s_waitcnt lgkmcnt(0)                                       // 000000006068: BF8CC07F
	v_mov_b32_e32 v8, s5                                       // 00000000606C: 7E100205
	v_add_co_u32_e32 v6, vcc, s4, v6                           // 000000006070: 320C0C04
	v_addc_co_u32_e32 v7, vcc, v8, v7, vcc                     // 000000006074: 380E0F08
	global_store_dword v[6:7], v21, off                        // 000000006078: DC708000 007F1506
	s_or_b64 exec, exec, s[0:1]                                // 000000006080: 87FE007E
	v_add_co_u32_e32 v6, vcc, 32, v4                           // 000000006084: 320C08A0
	v_addc_co_u32_e32 v7, vcc, 0, v5, vcc                      // 000000006088: 380E0A80
	v_cmp_lt_u64_e32 vcc, v[6:7], v[0:1]                       // 00000000608C: 7DD20106
	s_and_b64 exec, exec, vcc                                  // 000000006090: 86FE6A7E
	s_cbranch_execz 10                                         // 000000006094: BF88000A <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x5c0>
	v_add_co_u32_e32 v0, vcc, v4, v2                           // 000000006098: 32000504
	v_addc_co_u32_e32 v1, vcc, v5, v3, vcc                     // 00000000609C: 38020705
	v_lshlrev_b64 v[0:1], 2, v[0:1]                            // 0000000060A0: D28F0000 00020082
	s_waitcnt lgkmcnt(0)                                       // 0000000060A8: BF8CC07F
	v_mov_b32_e32 v2, s5                                       // 0000000060AC: 7E040205
	v_add_co_u32_e32 v0, vcc, s4, v0                           // 0000000060B0: 32000004
	v_addc_co_u32_e32 v1, vcc, v2, v1, vcc                     // 0000000060B4: 38020302
	global_store_dword v[0:1], v20, off offset:128             // 0000000060B8: DC708080 007F1400
	s_endpgm                                                   // 0000000060C0: BF810000
