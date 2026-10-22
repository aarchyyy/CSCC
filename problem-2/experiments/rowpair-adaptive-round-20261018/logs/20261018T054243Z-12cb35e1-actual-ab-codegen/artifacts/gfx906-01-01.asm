
/root/private_data/p2-workspace-20261008/experiments/rowpair-adaptive-round-20261018/artifacts/actual-ab-codegen-v2/gfx906-01-01.co:	file format elf64-amdgpu

Disassembly of section .text:

0000000000003000 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf>:
	s_load_dwordx2 s[0:1], s[4:5], 0x0                         // 000000003000: C0060002 00000000
	s_mov_b32 s3, 0                                            // 000000003008: BE830080
	s_mov_b32 s2, s7                                           // 00000000300C: BE820007
	s_mov_b32 s7, s3                                           // 000000003010: BE870003
	s_lshl_b64 s[6:7], s[6:7], 3                               // 000000003014: 8E868306
	v_mov_b32_e32 v2, s7                                       // 000000003018: 7E040207
	v_add_co_u32_e32 v4, vcc, s6, v1                           // 00000000301C: 32080206
	v_addc_co_u32_e32 v5, vcc, 0, v2, vcc                      // 000000003020: 380A0480
	s_waitcnt lgkmcnt(0)                                       // 000000003024: BF8CC07F
	s_ashr_i32 s7, s0, 31                                      // 000000003028: 90079F00
	s_mov_b32 s6, s0                                           // 00000000302C: BE860000
	v_cmp_gt_u64_e32 vcc, s[6:7], v[4:5]                       // 000000003030: 7DD80806
	s_and_saveexec_b64 s[6:7], vcc                             // 000000003034: BE86206A
	s_cbranch_execz 192                                        // 000000003038: BF8800C0 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x33c>
	s_lshl_b64 s[2:3], s[2:3], 7                               // 00000000303C: 8E828702
	v_lshlrev_b32_e32 v0, 2, v0                                // 000000003040: 24000082
	v_mov_b32_e32 v1, s3                                       // 000000003044: 7E020203
	v_add_co_u32_e32 v6, vcc, s2, v0                           // 000000003048: 320C0002
	v_addc_co_u32_e32 v7, vcc, 0, v1, vcc                      // 00000000304C: 380E0280
	s_ashr_i32 s3, s1, 31                                      // 000000003050: 90039F01
	s_mov_b32 s2, s1                                           // 000000003054: BE820001
	v_cmp_gt_u64_e32 vcc, s[2:3], v[6:7]                       // 000000003058: 7DD80C02
	s_and_b64 exec, exec, vcc                                  // 00000000305C: 86FE6A7E
	s_cbranch_execz 182                                        // 000000003060: BF8800B6 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x33c>
	s_load_dwordx2 s[0:1], s[4:5], 0x8                         // 000000003064: C0060002 00000008
	s_load_dwordx2 s[10:11], s[4:5], 0x10                      // 00000000306C: C0060282 00000010
	s_load_dwordx2 s[8:9], s[4:5], 0x18                        // 000000003074: C0060202 00000018
	s_load_dwordx2 s[6:7], s[4:5], 0x20                        // 00000000307C: C0060182 00000020
	v_lshlrev_b64 v[0:1], 2, v[4:5]                            // 000000003084: D28F0000 00020882
	s_waitcnt lgkmcnt(0)                                       // 00000000308C: BF8CC07F
	v_mov_b32_e32 v2, s1                                       // 000000003090: 7E040201
	v_add_co_u32_e32 v0, vcc, s0, v0                           // 000000003094: 32000000
	v_addc_co_u32_e32 v1, vcc, v2, v1, vcc                     // 000000003098: 38020302
	global_load_dwordx2 v[8:9], v[0:1], off                    // 00000000309C: DC548000 087F0000
	s_load_dwordx2 s[4:5], s[4:5], 0x28                        // 0000000030A4: C0060102 00000028
	v_mov_b32_e32 v0, 0                                        // 0000000030AC: 7E000280
	v_mov_b32_e32 v1, 0                                        // 0000000030B0: 7E020280
	v_mov_b32_e32 v2, 0                                        // 0000000030B4: 7E040280
	s_waitcnt vmcnt(0)                                         // 0000000030B8: BF8C0F70
	v_sub_u32_e32 v3, v9, v8                                   // 0000000030BC: 6A061109
	v_cmp_lt_i32_e32 vcc, 3, v3                                // 0000000030C0: 7D820683
	v_mov_b32_e32 v3, 0                                        // 0000000030C4: 7E060280
	s_and_saveexec_b64 s[12:13], vcc                           // 0000000030C8: BE8C206A
	s_cbranch_execz 90                                         // 0000000030CC: BF88005A <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x238>
	v_ashrrev_i32_e32 v1, 31, v8                               // 0000000030D0: 2202109F
	v_mov_b32_e32 v0, v8                                       // 0000000030D4: 7E000308
	v_lshlrev_b64 v[10:11], 2, v[0:1]                          // 0000000030D8: D28F000A 00020082
	v_sub_u32_e32 v8, 0, v8                                    // 0000000030E0: 6A101080
	s_mov_b64 s[14:15], 0                                      // 0000000030E4: BE8E0180
	v_mov_b32_e32 v0, 0                                        // 0000000030E8: 7E000280
	s_mov_b64 s[16:17], s[8:9]                                 // 0000000030EC: BE900108
	s_mov_b64 s[18:19], s[10:11]                               // 0000000030F0: BE92010A
	v_mov_b32_e32 v1, 0                                        // 0000000030F4: 7E020280
	v_mov_b32_e32 v2, 0                                        // 0000000030F8: 7E040280
	v_mov_b32_e32 v3, 0                                        // 0000000030FC: 7E060280
	v_mov_b32_e32 v13, s19                                     // 000000003100: 7E1A0213
	v_add_co_u32_e64 v12, s[0:1], s18, v10                     // 000000003104: D119000C 00021412
	v_mov_b32_e32 v14, s17                                     // 00000000310C: 7E1C0211
	v_add_co_u32_e32 v28, vcc, s16, v10                        // 000000003110: 32381410
	v_addc_co_u32_e64 v13, s[0:1], v13, v11, s[0:1]            // 000000003114: D11C000D 0002170D
	v_addc_co_u32_e32 v29, vcc, v14, v11, vcc                  // 00000000311C: 383A170E
	global_load_dwordx4 v[12:15], v[12:13], off                // 000000003120: DC5C8000 0C7F000C
	v_mov_b32_e32 v32, s7                                      // 000000003128: 7E400207
	s_add_u32 s18, s18, 16                                     // 00000000312C: 80129012
	v_add_u32_e32 v8, -4, v8                                   // 000000003130: 681010C4
	s_addc_u32 s19, s19, 0                                     // 000000003134: 82138013
	s_add_u32 s16, s16, 16                                     // 000000003138: 80109010
	s_addc_u32 s17, s17, 0                                     // 00000000313C: 82118011
	s_waitcnt vmcnt(0)                                         // 000000003140: BF8C0F70
	v_mad_i64_i32 v[16:17], s[0:1], v12, s2, v[6:7]            // 000000003144: D1E90010 0418050C
	v_mad_i64_i32 v[12:13], s[0:1], v13, s2, v[6:7]            // 00000000314C: D1E9000C 0418050D
	v_lshlrev_b64 v[16:17], 2, v[16:17]                        // 000000003154: D28F0010 00022082
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 00000000315C: D28F000C 00021882
	v_add_co_u32_e32 v30, vcc, s6, v16                         // 000000003164: 323C2006
	v_addc_co_u32_e32 v31, vcc, v32, v17, vcc                  // 000000003168: 383E2320
	v_add_co_u32_e32 v12, vcc, s6, v12                         // 00000000316C: 32181806
	v_addc_co_u32_e32 v13, vcc, v32, v13, vcc                  // 000000003170: 381A1B20
	global_load_dwordx4 v[16:19], v[28:29], off                // 000000003174: DC5C8000 107F001C
	global_load_dwordx4 v[20:23], v[30:31], off                // 00000000317C: DC5C8000 147F001E
	global_load_dwordx4 v[24:27], v[12:13], off                // 000000003184: DC5C8000 187F000C
	v_mad_i64_i32 v[12:13], s[0:1], v14, s2, v[6:7]            // 00000000318C: D1E9000C 0418050E
	v_mad_i64_i32 v[14:15], s[0:1], v15, s2, v[6:7]            // 000000003194: D1E9000E 0418050F
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 00000000319C: D28F000C 00021882
	v_add_co_u32_e32 v28, vcc, s6, v12                         // 0000000031A4: 32381806
	v_addc_co_u32_e32 v29, vcc, v32, v13, vcc                  // 0000000031A8: 383A1B20
	v_lshlrev_b64 v[12:13], 2, v[14:15]                        // 0000000031AC: D28F000C 00021C82
	v_add_co_u32_e32 v30, vcc, s6, v12                         // 0000000031B4: 323C1806
	v_addc_co_u32_e32 v31, vcc, v32, v13, vcc                  // 0000000031B8: 383E1B20
	s_waitcnt vmcnt(1)                                         // 0000000031BC: BF8C0F71
	v_fmac_f32_e32 v0, v16, v20                                // 0000000031C0: 76002910
	v_fmac_f32_e32 v1, v16, v21                                // 0000000031C4: 76022B10
	v_fmac_f32_e32 v2, v16, v22                                // 0000000031C8: 76042D10
	v_fmac_f32_e32 v3, v16, v23                                // 0000000031CC: 76062F10
	global_load_dwordx4 v[12:15], v[28:29], off                // 0000000031D0: DC5C8000 0C7F001C
	global_load_dwordx4 v[20:23], v[30:31], off                // 0000000031D8: DC5C8000 147F001E
	s_waitcnt vmcnt(2)                                         // 0000000031E0: BF8C0F72
	v_fmac_f32_e32 v0, v17, v24                                // 0000000031E4: 76003111
	v_fmac_f32_e32 v1, v17, v25                                // 0000000031E8: 76023311
	v_fmac_f32_e32 v2, v17, v26                                // 0000000031EC: 76043511
	v_fmac_f32_e32 v3, v17, v27                                // 0000000031F0: 76063711
	v_add_u32_e32 v16, v9, v8                                  // 0000000031F4: 68201109
	v_cmp_gt_i32_e32 vcc, 4, v16                               // 0000000031F8: 7D882084
	s_or_b64 s[14:15], vcc, s[14:15]                           // 0000000031FC: 878E0E6A
	s_waitcnt vmcnt(1)                                         // 000000003200: BF8C0F71
	v_fmac_f32_e32 v0, v18, v12                                // 000000003204: 76001912
	v_fmac_f32_e32 v1, v18, v13                                // 000000003208: 76021B12
	v_fmac_f32_e32 v2, v18, v14                                // 00000000320C: 76041D12
	v_fmac_f32_e32 v3, v18, v15                                // 000000003210: 76061F12
	s_waitcnt vmcnt(0)                                         // 000000003214: BF8C0F70
	v_fmac_f32_e32 v0, v19, v20                                // 000000003218: 76002913
	v_fmac_f32_e32 v1, v19, v21                                // 00000000321C: 76022B13
	v_fmac_f32_e32 v2, v19, v22                                // 000000003220: 76042D13
	v_fmac_f32_e32 v3, v19, v23                                // 000000003224: 76062F13
	s_andn2_b64 exec, exec, s[14:15]                           // 000000003228: 89FE0E7E
	s_cbranch_execnz 65460                                     // 00000000322C: BF89FFB4 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x100>
	s_or_b64 exec, exec, s[14:15]                              // 000000003230: 87FE0E7E
	v_sub_u32_e32 v8, 0, v8                                    // 000000003234: 6A101080
	s_or_b64 exec, exec, s[12:13]                              // 000000003238: 87FE0C7E
	v_cmp_lt_i32_e32 vcc, v8, v9                               // 00000000323C: 7D821308
	s_and_saveexec_b64 s[0:1], vcc                             // 000000003240: BE80206A
	s_cbranch_execz 40                                         // 000000003244: BF880028 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x2e8>
	v_ashrrev_i32_e32 v11, 31, v8                              // 000000003248: 2216109F
	v_mov_b32_e32 v10, v8                                      // 00000000324C: 7E140308
	v_lshlrev_b64 v[12:13], 2, v[10:11]                        // 000000003250: D28F000C 00021482
	v_mov_b32_e32 v11, s11                                     // 000000003258: 7E16020B
	v_add_co_u32_e32 v10, vcc, s10, v12                        // 00000000325C: 3214180A
	v_addc_co_u32_e32 v11, vcc, v11, v13, vcc                  // 000000003260: 38161B0B
	v_mov_b32_e32 v14, s9                                      // 000000003264: 7E1C0209
	v_add_co_u32_e32 v12, vcc, s8, v12                         // 000000003268: 32181808
	v_addc_co_u32_e32 v13, vcc, v14, v13, vcc                  // 00000000326C: 381A1B0E
	s_mov_b64 s[8:9], 0                                        // 000000003270: BE880180
	global_load_dword v14, v[10:11], off                       // 000000003274: DC508000 0E7F000A
	global_load_dword v18, v[12:13], off                       // 00000000327C: DC508000 127F000C
	v_mov_b32_e32 v16, s7                                      // 000000003284: 7E200207
	v_add_u32_e32 v8, 1, v8                                    // 000000003288: 68101081
	s_waitcnt vmcnt(1)                                         // 00000000328C: BF8C0F71
	v_mad_i64_i32 v[14:15], s[10:11], v14, s2, v[6:7]          // 000000003290: D1E90A0E 0418050E
	v_lshlrev_b64 v[14:15], 2, v[14:15]                        // 000000003298: D28F000E 00021C82
	v_add_co_u32_e32 v14, vcc, s6, v14                         // 0000000032A0: 321C1C06
	v_addc_co_u32_e32 v15, vcc, v16, v15, vcc                  // 0000000032A4: 381E1F10
	global_load_dwordx4 v[14:17], v[14:15], off                // 0000000032A8: DC5C8000 0E7F000E
	v_add_co_u32_e32 v10, vcc, 4, v10                          // 0000000032B0: 32141484
	v_addc_co_u32_e32 v11, vcc, 0, v11, vcc                    // 0000000032B4: 38161680
	v_add_co_u32_e32 v12, vcc, 4, v12                          // 0000000032B8: 32181884
	v_addc_co_u32_e32 v13, vcc, 0, v13, vcc                    // 0000000032BC: 381A1A80
	v_cmp_ge_i32_e32 vcc, v8, v9                               // 0000000032C0: 7D8C1308
	s_or_b64 s[8:9], vcc, s[8:9]                               // 0000000032C4: 8788086A
	s_waitcnt vmcnt(0)                                         // 0000000032C8: BF8C0F70
	v_fmac_f32_e32 v0, v18, v14                                // 0000000032CC: 76001D12
	v_fmac_f32_e32 v1, v18, v15                                // 0000000032D0: 76021F12
	v_fmac_f32_e32 v2, v18, v16                                // 0000000032D4: 76042112
	v_fmac_f32_e32 v3, v18, v17                                // 0000000032D8: 76062312
	s_andn2_b64 exec, exec, s[8:9]                             // 0000000032DC: 89FE087E
	s_cbranch_execnz 65508                                     // 0000000032E0: BF89FFE4 <_ZN14diag_variant_b12_GLOBAL__N_116csr_vector4_tileEiiPKiS2_PKfS4_Pf+0x274>
	s_or_b64 exec, exec, s[8:9]                                // 0000000032E4: 87FE087E
	s_or_b64 exec, exec, s[0:1]                                // 0000000032E8: 87FE007E
	v_mul_lo_u32 v8, v5, s2                                    // 0000000032EC: D2850008 00000505
	v_mul_lo_u32 v9, v4, s3                                    // 0000000032F4: D2850009 00000704
	v_mad_u64_u32 v[4:5], s[0:1], v4, s2, 0                    // 0000000032FC: D1E80004 02000504
	v_add3_u32 v5, v5, v9, v8                                  // 000000003304: D1FF0005 04221305
	v_lshlrev_b64 v[4:5], 2, v[4:5]                            // 00000000330C: D28F0004 00020882
	s_waitcnt lgkmcnt(0)                                       // 000000003314: BF8CC07F
	v_mov_b32_e32 v8, s5                                       // 000000003318: 7E100205
	v_add_co_u32_e32 v9, vcc, s4, v4                           // 00000000331C: 32120804
	v_addc_co_u32_e32 v8, vcc, v8, v5, vcc                     // 000000003320: 38100B08
	v_lshlrev_b64 v[4:5], 2, v[6:7]                            // 000000003324: D28F0004 00020C82
	v_add_co_u32_e32 v4, vcc, v9, v4                           // 00000000332C: 32080909
	v_addc_co_u32_e32 v5, vcc, v8, v5, vcc                     // 000000003330: 380A0B08
	global_store_dwordx4 v[4:5], v[0:3], off                   // 000000003334: DC7C8000 007F0004
	s_endpgm                                                   // 00000000333C: BF810000
		...

0000000000003400 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf>:
	s_load_dwordx2 s[0:1], s[4:5], 0x0                         // 000000003400: C0060002 00000000
	s_mov_b32 s3, 0                                            // 000000003408: BE830080
	s_mov_b32 s2, s7                                           // 00000000340C: BE820007
	s_mov_b32 s7, s3                                           // 000000003410: BE870003
	s_lshl_b64 s[6:7], s[6:7], 3                               // 000000003414: 8E868306
	v_mov_b32_e32 v2, s7                                       // 000000003418: 7E040207
	v_add_co_u32_e32 v8, vcc, s6, v1                           // 00000000341C: 32100206
	v_addc_co_u32_e32 v9, vcc, 0, v2, vcc                      // 000000003420: 38120480
	s_waitcnt lgkmcnt(0)                                       // 000000003424: BF8CC07F
	s_ashr_i32 s7, s0, 31                                      // 000000003428: 90079F00
	s_mov_b32 s6, s0                                           // 00000000342C: BE860000
	v_cmp_gt_u64_e32 vcc, s[6:7], v[8:9]                       // 000000003430: 7DD81006
	s_and_saveexec_b64 s[6:7], vcc                             // 000000003434: BE86206A
	s_cbranch_execz 221                                        // 000000003438: BF8800DD <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x3b0>
	s_lshl_b64 s[2:3], s[2:3], 8                               // 00000000343C: 8E828802
	v_lshlrev_b32_e32 v0, 2, v0                                // 000000003440: 24000082
	v_mov_b32_e32 v1, s3                                       // 000000003444: 7E020203
	v_add_co_u32_e32 v10, vcc, s2, v0                          // 000000003448: 32140002
	v_addc_co_u32_e32 v11, vcc, 0, v1, vcc                     // 00000000344C: 38160280
	s_ashr_i32 s7, s1, 31                                      // 000000003450: 90079F01
	s_mov_b32 s6, s1                                           // 000000003454: BE860001
	v_cmp_gt_u64_e32 vcc, s[6:7], v[10:11]                     // 000000003458: 7DD81406
	s_and_b64 exec, exec, vcc                                  // 00000000345C: 86FE6A7E
	s_cbranch_execz 211                                        // 000000003460: BF8800D3 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x3b0>
	s_load_dwordx2 s[0:1], s[4:5], 0x8                         // 000000003464: C0060002 00000008
	s_load_dwordx2 s[8:9], s[4:5], 0x28                        // 00000000346C: C0060202 00000028
	v_lshlrev_b64 v[0:1], 2, v[8:9]                            // 000000003474: D28F0000 00021082
	v_mov_b32_e32 v7, 0                                        // 00000000347C: 7E0E0280
	v_mov_b32_e32 v6, 0                                        // 000000003480: 7E0C0280
	s_waitcnt lgkmcnt(0)                                       // 000000003484: BF8CC07F
	v_mov_b32_e32 v2, s1                                       // 000000003488: 7E040201
	v_add_co_u32_e32 v0, vcc, s0, v0                           // 00000000348C: 32000000
	v_addc_co_u32_e32 v1, vcc, v2, v1, vcc                     // 000000003490: 38020302
	global_load_dwordx2 v[12:13], v[0:1], off                  // 000000003494: DC548000 0C7F0000
	v_add_co_u32_e32 v14, vcc, 0x80, v10                       // 00000000349C: 321C14FF 00000080
	v_addc_co_u32_e32 v15, vcc, 0, v11, vcc                    // 0000000034A4: 381E1680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[14:15]                     // 0000000034A8: 7DD81C06
	v_cmp_le_u64_e64 s[0:1], s[6:7], v[14:15]                  // 0000000034AC: D0EB0000 00021C06
	v_mov_b32_e32 v5, 0                                        // 0000000034B4: 7E0A0280
	v_mov_b32_e32 v4, 0                                        // 0000000034B8: 7E080280
	v_mov_b32_e32 v3, 0                                        // 0000000034BC: 7E060280
	v_mov_b32_e32 v2, v7                                       // 0000000034C0: 7E040307
	v_mov_b32_e32 v1, v7                                       // 0000000034C4: 7E020307
	v_mov_b32_e32 v0, v7                                       // 0000000034C8: 7E000307
	s_waitcnt vmcnt(0)                                         // 0000000034CC: BF8C0F70
	v_cmp_lt_i32_e64 s[2:3], v12, v13                          // 0000000034D0: D0C10002 00021B0C
	s_and_saveexec_b64 s[10:11], s[2:3]                        // 0000000034D8: BE8A2002
	s_cbranch_execz 152                                        // 0000000034DC: BF880098 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x340>
	s_load_dwordx2 s[14:15], s[4:5], 0x10                      // 0000000034E0: C0060382 00000010
	s_load_dwordx2 s[12:13], s[4:5], 0x18                      // 0000000034E8: C0060302 00000018
	s_load_dwordx2 s[2:3], s[4:5], 0x20                        // 0000000034F0: C0060082 00000020
	s_and_saveexec_b64 s[4:5], s[0:1]                          // 0000000034F8: BE842000
	s_xor_b64 s[4:5], exec, s[4:5]                             // 0000000034FC: 8884047E
	s_cbranch_execz 62                                         // 000000003500: BF88003E <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x1fc>
	v_lshlrev_b64 v[0:1], 2, v[10:11]                          // 000000003504: D28F0000 00021482
	s_waitcnt lgkmcnt(0)                                       // 00000000350C: BF8CC07F
	v_mov_b32_e32 v2, s3                                       // 000000003510: 7E040203
	v_add_co_u32_e64 v14, s[0:1], s2, v0                       // 000000003514: D119000E 00020002
	v_addc_co_u32_e64 v15, s[0:1], v2, v1, s[0:1]              // 00000000351C: D11C000F 00020302
	v_ashrrev_i32_e32 v1, 31, v12                              // 000000003524: 2202189F
	v_mov_b32_e32 v0, v12                                      // 000000003528: 7E00030C
	v_lshlrev_b64 v[0:1], 2, v[0:1]                            // 00000000352C: D28F0000 00020082
	v_mov_b32_e32 v2, s15                                      // 000000003534: 7E04020F
	v_add_co_u32_e64 v4, s[0:1], s14, v0                       // 000000003538: D1190004 0002000E
	v_addc_co_u32_e64 v5, s[0:1], v2, v1, s[0:1]               // 000000003540: D11C0005 00020302
	v_mov_b32_e32 v2, s13                                      // 000000003548: 7E04020D
	v_add_co_u32_e64 v6, s[0:1], s12, v0                       // 00000000354C: D1190006 0002000C
	v_mov_b32_e32 v0, 0                                        // 000000003554: 7E000280
	v_addc_co_u32_e64 v7, s[0:1], v2, v1, s[0:1]               // 000000003558: D11C0007 00020302
	s_mov_b64 s[16:17], 0                                      // 000000003560: BE900180
	v_mov_b32_e32 v1, v0                                       // 000000003564: 7E020300
	v_mov_b32_e32 v2, v0                                       // 000000003568: 7E040300
	v_mov_b32_e32 v3, v0                                       // 00000000356C: 7E060300
	global_load_dword v16, v[4:5], off                         // 000000003570: DC508000 107F0004
	global_load_dword v20, v[6:7], off                         // 000000003578: DC508000 147F0006
	v_add_u32_e32 v12, 1, v12                                  // 000000003580: 68181881
	s_waitcnt vmcnt(1)                                         // 000000003584: BF8C0F71
	v_mad_i64_i32 v[16:17], s[0:1], v16, s6, 0                 // 000000003588: D1E90010 02000D10
	v_lshlrev_b64 v[16:17], 2, v[16:17]                        // 000000003590: D28F0010 00022082
	v_add_co_u32_e64 v16, s[0:1], v14, v16                     // 000000003598: D1190010 0002210E
	v_addc_co_u32_e64 v17, s[0:1], v15, v17, s[0:1]            // 0000000035A0: D11C0011 0002230F
	global_load_dwordx4 v[16:19], v[16:17], off                // 0000000035A8: DC5C8000 107F0010
	v_add_co_u32_e64 v4, s[0:1], 4, v4                         // 0000000035B0: D1190004 00020884
	v_addc_co_u32_e64 v5, s[0:1], 0, v5, s[0:1]                // 0000000035B8: D11C0005 00020A80
	v_add_co_u32_e64 v6, s[0:1], 4, v6                         // 0000000035C0: D1190006 00020C84
	v_addc_co_u32_e64 v7, s[0:1], 0, v7, s[0:1]                // 0000000035C8: D11C0007 00020E80
	v_cmp_ge_i32_e64 s[0:1], v12, v13                          // 0000000035D0: D0C60000 00021B0C
	s_or_b64 s[16:17], s[0:1], s[16:17]                        // 0000000035D8: 87901000
	s_waitcnt vmcnt(0)                                         // 0000000035DC: BF8C0F70
	v_fmac_f32_e32 v0, v20, v16                                // 0000000035E0: 76002114
	v_fmac_f32_e32 v1, v20, v17                                // 0000000035E4: 76022314
	v_fmac_f32_e32 v2, v20, v18                                // 0000000035E8: 76042514
	v_fmac_f32_e32 v3, v20, v19                                // 0000000035EC: 76062714
	s_andn2_b64 exec, exec, s[16:17]                           // 0000000035F0: 89FE107E
	s_cbranch_execnz 65502                                     // 0000000035F4: BF89FFDE <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x170>
	s_or_b64 exec, exec, s[16:17]                              // 0000000035F8: 87FE107E
	s_or_saveexec_b64 s[4:5], s[4:5]                           // 0000000035FC: BE842104
	v_mov_b32_e32 v4, 0                                        // 000000003600: 7E080280
	v_mov_b32_e32 v5, 0                                        // 000000003604: 7E0A0280
	v_mov_b32_e32 v6, 0                                        // 000000003608: 7E0C0280
	v_mov_b32_e32 v7, 0                                        // 00000000360C: 7E0E0280
	s_xor_b64 exec, exec, s[4:5]                               // 000000003610: 88FE047E
	s_cbranch_execz 73                                         // 000000003614: BF880049 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x33c>
	v_ashrrev_i32_e32 v1, 31, v12                              // 000000003618: 2202189F
	v_mov_b32_e32 v0, v12                                      // 00000000361C: 7E00030C
	v_lshlrev_b64 v[0:1], 2, v[0:1]                            // 000000003620: D28F0000 00020082
	s_waitcnt lgkmcnt(0)                                       // 000000003628: BF8CC07F
	v_mov_b32_e32 v2, s15                                      // 00000000362C: 7E04020F
	v_add_co_u32_e64 v14, s[0:1], s14, v0                      // 000000003630: D119000E 0002000E
	v_addc_co_u32_e64 v15, s[0:1], v2, v1, s[0:1]              // 000000003638: D11C000F 00020302
	v_mov_b32_e32 v2, s13                                      // 000000003640: 7E04020D
	v_add_co_u32_e64 v16, s[0:1], s12, v0                      // 000000003644: D1190010 0002000C
	v_mov_b32_e32 v0, 0                                        // 00000000364C: 7E000280
	v_lshlrev_b64 v[18:19], 2, v[10:11]                        // 000000003650: D28F0012 00021482
	v_addc_co_u32_e64 v17, s[0:1], v2, v1, s[0:1]              // 000000003658: D11C0011 00020302
	s_mov_b64 s[12:13], 0                                      // 000000003660: BE8C0180
	v_mov_b32_e32 v1, v0                                       // 000000003664: 7E020300
	v_mov_b32_e32 v2, v0                                       // 000000003668: 7E040300
	v_mov_b32_e32 v3, v0                                       // 00000000366C: 7E060300
	v_mov_b32_e32 v4, v0                                       // 000000003670: 7E080300
	v_mov_b32_e32 v5, v0                                       // 000000003674: 7E0A0300
	v_mov_b32_e32 v6, v0                                       // 000000003678: 7E0C0300
	v_mov_b32_e32 v7, v0                                       // 00000000367C: 7E0E0300
	global_load_dword v20, v[14:15], off                       // 000000003680: DC508000 147F000E
	v_mov_b32_e32 v22, s3                                      // 000000003688: 7E2C0203
	global_load_dword v30, v[16:17], off                       // 00000000368C: DC508000 1E7F0010
	v_add_u32_e32 v12, 1, v12                                  // 000000003694: 68181881
	s_waitcnt vmcnt(1)                                         // 000000003698: BF8C0F71
	v_mad_i64_i32 v[20:21], s[0:1], v20, s6, 0                 // 00000000369C: D1E90014 02000D14
	v_lshlrev_b64 v[20:21], 2, v[20:21]                        // 0000000036A4: D28F0014 00022882
	v_add_co_u32_e64 v20, s[0:1], s2, v20                      // 0000000036AC: D1190014 00022802
	v_addc_co_u32_e64 v21, s[0:1], v22, v21, s[0:1]            // 0000000036B4: D11C0015 00022B16
	v_add_co_u32_e64 v28, s[0:1], v20, v18                     // 0000000036BC: D119001C 00022514
	v_addc_co_u32_e64 v29, s[0:1], v21, v19, s[0:1]            // 0000000036C4: D11C001D 00022715
	global_load_dwordx4 v[20:23], v[28:29], off offset:512     // 0000000036CC: DC5C8200 147F001C
	global_load_dwordx4 v[24:27], v[28:29], off                // 0000000036D4: DC5C8000 187F001C
	v_add_co_u32_e64 v14, s[0:1], 4, v14                       // 0000000036DC: D119000E 00021C84
	v_addc_co_u32_e64 v15, s[0:1], 0, v15, s[0:1]              // 0000000036E4: D11C000F 00021E80
	v_add_co_u32_e64 v16, s[0:1], 4, v16                       // 0000000036EC: D1190010 00022084
	v_addc_co_u32_e64 v17, s[0:1], 0, v17, s[0:1]              // 0000000036F4: D11C0011 00022280
	v_cmp_ge_i32_e64 s[0:1], v12, v13                          // 0000000036FC: D0C60000 00021B0C
	s_or_b64 s[12:13], s[0:1], s[12:13]                        // 000000003704: 878C0C00
	s_waitcnt vmcnt(1)                                         // 000000003708: BF8C0F71
	v_fmac_f32_e32 v4, v30, v20                                // 00000000370C: 7608291E
	v_fmac_f32_e32 v5, v30, v21                                // 000000003710: 760A2B1E
	v_fmac_f32_e32 v6, v30, v22                                // 000000003714: 760C2D1E
	v_fmac_f32_e32 v7, v30, v23                                // 000000003718: 760E2F1E
	s_waitcnt vmcnt(0)                                         // 00000000371C: BF8C0F70
	v_fmac_f32_e32 v0, v30, v24                                // 000000003720: 7600311E
	v_fmac_f32_e32 v1, v30, v25                                // 000000003724: 7602331E
	v_fmac_f32_e32 v2, v30, v26                                // 000000003728: 7604351E
	v_fmac_f32_e32 v3, v30, v27                                // 00000000372C: 7606371E
	s_andn2_b64 exec, exec, s[12:13]                           // 000000003730: 89FE0C7E
	s_cbranch_execnz 65490                                     // 000000003734: BF89FFD2 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x280>
	s_or_b64 exec, exec, s[12:13]                              // 000000003738: 87FE0C7E
	s_or_b64 exec, exec, s[4:5]                                // 00000000373C: 87FE047E
	s_or_b64 exec, exec, s[10:11]                              // 000000003740: 87FE0A7E
	v_mul_lo_u32 v12, v9, s6                                   // 000000003744: D285000C 00000D09
	v_mul_lo_u32 v13, v8, s7                                   // 00000000374C: D285000D 00000F08
	v_mad_u64_u32 v[8:9], s[0:1], v8, s6, 0                    // 000000003754: D1E80008 02000D08
	v_add3_u32 v9, v9, v13, v12                                // 00000000375C: D1FF0009 04321B09
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 000000003764: D28F0008 00021082
	v_mov_b32_e32 v12, s9                                      // 00000000376C: 7E180209
	v_add_co_u32_e64 v13, s[0:1], s8, v8                       // 000000003770: D119000D 00021008
	v_addc_co_u32_e64 v12, s[0:1], v12, v9, s[0:1]             // 000000003778: D11C000C 0002130C
	v_lshlrev_b64 v[8:9], 2, v[10:11]                          // 000000003780: D28F0008 00021482
	v_add_co_u32_e64 v8, s[0:1], v13, v8                       // 000000003788: D1190008 0002110D
	v_addc_co_u32_e64 v9, s[0:1], v12, v9, s[0:1]              // 000000003790: D11C0009 0002130C
	global_store_dwordx4 v[8:9], v[0:3], off                   // 000000003798: DC7C8000 007F0008
	s_and_b64 exec, exec, vcc                                  // 0000000037A0: 86FE6A7E
	s_cbranch_execz 2                                          // 0000000037A4: BF880002 <_ZN14diag_variant_b12_GLOBAL__N_112csr_dual4_p1EiiPKiS2_PKfS4_Pf+0x3b0>
	global_store_dwordx4 v[8:9], v[4:7], off offset:512        // 0000000037A8: DC7C8200 007F0408
	s_endpgm                                                   // 0000000037B0: BF810000
		...

0000000000003800 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf>:
	s_load_dwordx2 s[0:1], s[4:5], 0x0                         // 000000003800: C0060002 00000000
	v_lshl_add_u32 v1, s6, 2, v1                               // 000000003808: D1FD0001 04050406
	v_readfirstlane_b32 s6, v1                                 // 000000003810: 7E0C0501
	s_waitcnt lgkmcnt(0)                                       // 000000003814: BF8CC07F
	s_cmp_ge_u32 s6, s0                                        // 000000003818: BF090006
	s_cbranch_scc1 167                                         // 00000000381C: BF8500A7 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0x2bc>
	s_mov_b32 s2, s7                                           // 000000003820: BE820007
	s_mov_b32 s3, 0                                            // 000000003824: BE830080
	s_lshl_b64 s[2:3], s[2:3], 8                               // 000000003828: 8E828802
	v_lshlrev_b32_e32 v0, 2, v0                                // 00000000382C: 24000082
	v_mov_b32_e32 v1, s3                                       // 000000003830: 7E020203
	v_add_co_u32_e32 v4, vcc, s2, v0                           // 000000003834: 32080002
	v_addc_co_u32_e32 v5, vcc, 0, v1, vcc                      // 000000003838: 380A0280
	s_ashr_i32 s9, s1, 31                                      // 00000000383C: 90099F01
	s_mov_b32 s8, s1                                           // 000000003840: BE880001
	v_cmp_gt_u64_e32 vcc, s[8:9], v[4:5]                       // 000000003844: 7DD80808
	s_and_saveexec_b64 s[0:1], vcc                             // 000000003848: BE80206A
	s_cbranch_execz 155                                        // 00000000384C: BF88009B <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0x2bc>
	s_load_dwordx2 s[0:1], s[4:5], 0x8                         // 000000003850: C0060002 00000008
	s_load_dwordx2 s[18:19], s[4:5], 0x10                      // 000000003858: C0060482 00000010
	s_load_dwordx2 s[16:17], s[4:5], 0x18                      // 000000003860: C0060402 00000018
	s_load_dwordx2 s[12:13], s[4:5], 0x20                      // 000000003868: C0060302 00000020
	s_ashr_i32 s7, s6, 31                                      // 000000003870: 90079F06
	s_lshl_b64 s[2:3], s[6:7], 2                               // 000000003874: 8E828206
	s_waitcnt lgkmcnt(0)                                       // 000000003878: BF8CC07F
	s_add_u32 s0, s0, s2                                       // 00000000387C: 80000200
	s_addc_u32 s1, s1, s3                                      // 000000003880: 82010301
	s_load_dwordx2 s[14:15], s[0:1], 0x0                       // 000000003884: C0060380 00000000
	s_load_dwordx2 s[10:11], s[4:5], 0x28                      // 00000000388C: C0060282 00000028
	v_mov_b32_e32 v0, 0                                        // 000000003894: 7E000280
	v_mov_b32_e32 v1, 0                                        // 000000003898: 7E020280
	v_mov_b32_e32 v2, 0                                        // 00000000389C: 7E040280
	s_waitcnt lgkmcnt(0)                                       // 0000000038A0: BF8CC07F
	s_sub_i32 s0, s15, s14                                     // 0000000038A4: 81800E0F
	s_cmp_lt_i32 s0, 4                                         // 0000000038A8: BF048400
	v_mov_b32_e32 v3, 0                                        // 0000000038AC: 7E060280
	s_cbranch_scc1 82                                          // 0000000038B0: BF850052 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0x1fc>
	s_ashr_i32 s1, s14, 31                                     // 0000000038B4: 90019F0E
	s_mov_b32 s0, s14                                          // 0000000038B8: BE80000E
	s_lshl_b64 s[4:5], s[0:1], 2                               // 0000000038BC: 8E848200
	s_sub_i32 s7, 0, s14                                       // 0000000038C0: 81870E80
	v_mov_b32_e32 v0, 0                                        // 0000000038C4: 7E000280
	s_mov_b64 s[20:21], s[16:17]                               // 0000000038C8: BE940110
	s_mov_b64 s[22:23], s[18:19]                               // 0000000038CC: BE960112
	v_mov_b32_e32 v1, 0                                        // 0000000038D0: 7E020280
	v_mov_b32_e32 v2, 0                                        // 0000000038D4: 7E040280
	v_mov_b32_e32 v3, 0                                        // 0000000038D8: 7E060280
	s_add_u32 s0, s20, s4                                      // 0000000038DC: 80000414
	s_addc_u32 s1, s21, s5                                     // 0000000038E0: 82010515
	s_add_u32 s24, s22, s4                                     // 0000000038E4: 80180416
	s_addc_u32 s25, s23, s5                                    // 0000000038E8: 82190517
	s_load_dwordx4 s[24:27], s[24:25], 0x0                     // 0000000038EC: C00A060C 00000000
	v_mov_b32_e32 v12, s8                                      // 0000000038F4: 7E180208
	v_mov_b32_e32 v14, s13                                     // 0000000038F8: 7E1C020D
	s_load_dwordx4 s[0:3], s[0:1], 0x0                         // 0000000038FC: C00A0000 00000000
	s_add_u32 s22, s22, 16                                     // 000000003904: 80169016
	s_waitcnt lgkmcnt(0)                                       // 000000003908: BF8CC07F
	v_mad_i64_i32 v[6:7], s[28:29], s24, v12, v[4:5]           // 00000000390C: D1E91C06 04121818
	v_mad_i64_i32 v[8:9], s[24:25], s25, v12, v[4:5]           // 000000003914: D1E91808 04121819
	v_mad_i64_i32 v[10:11], s[24:25], s26, v12, v[4:5]         // 00000000391C: D1E9180A 0412181A
	v_lshlrev_b64 v[6:7], 2, v[6:7]                            // 000000003924: D28F0006 00020C82
	v_mad_i64_i32 v[12:13], s[24:25], s27, v12, v[4:5]         // 00000000392C: D1E9180C 0412181B
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 000000003934: D28F0008 00021082
	v_add_co_u32_e32 v18, vcc, s12, v6                         // 00000000393C: 32240C0C
	v_addc_co_u32_e32 v19, vcc, v14, v7, vcc                   // 000000003940: 38260F0E
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000003944: D28F000A 00021482
	v_add_co_u32_e32 v20, vcc, s12, v8                         // 00000000394C: 3228100C
	v_addc_co_u32_e32 v21, vcc, v14, v9, vcc                   // 000000003950: 382A130E
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000003954: D28F000C 00021882
	v_add_co_u32_e32 v22, vcc, s12, v10                        // 00000000395C: 322C140C
	v_addc_co_u32_e32 v23, vcc, v14, v11, vcc                  // 000000003960: 382E170E
	v_add_co_u32_e32 v24, vcc, s12, v12                        // 000000003964: 3230180C
	v_addc_co_u32_e32 v25, vcc, v14, v13, vcc                  // 000000003968: 38321B0E
	global_load_dwordx4 v[6:9], v[18:19], off                  // 00000000396C: DC5C8000 067F0012
	global_load_dwordx4 v[10:13], v[20:21], off                // 000000003974: DC5C8000 0A7F0014
	global_load_dwordx4 v[14:17], v[22:23], off                // 00000000397C: DC5C8000 0E7F0016
	s_addc_u32 s23, s23, 0                                     // 000000003984: 82178017
	s_add_i32 s7, s7, -4                                       // 000000003988: 8107C407
	s_waitcnt vmcnt(2)                                         // 00000000398C: BF8C0F72
	v_fmac_f32_e32 v0, s0, v6                                  // 000000003990: 76000C00
	v_fmac_f32_e32 v1, s0, v7                                  // 000000003994: 76020E00
	v_fmac_f32_e32 v2, s0, v8                                  // 000000003998: 76041000
	v_fmac_f32_e32 v3, s0, v9                                  // 00000000399C: 76061200
	global_load_dwordx4 v[6:9], v[24:25], off                  // 0000000039A0: DC5C8000 067F0018
	s_add_i32 s0, s15, s7                                      // 0000000039A8: 8100070F
	s_add_u32 s20, s20, 16                                     // 0000000039AC: 80149014
	s_waitcnt vmcnt(2)                                         // 0000000039B0: BF8C0F72
	v_fmac_f32_e32 v0, s1, v10                                 // 0000000039B4: 76001401
	v_fmac_f32_e32 v1, s1, v11                                 // 0000000039B8: 76021601
	v_fmac_f32_e32 v2, s1, v12                                 // 0000000039BC: 76041801
	v_fmac_f32_e32 v3, s1, v13                                 // 0000000039C0: 76061A01
	s_addc_u32 s21, s21, 0                                     // 0000000039C4: 82158015
	s_waitcnt vmcnt(1)                                         // 0000000039C8: BF8C0F71
	v_fmac_f32_e32 v0, s2, v14                                 // 0000000039CC: 76001C02
	v_fmac_f32_e32 v1, s2, v15                                 // 0000000039D0: 76021E02
	v_fmac_f32_e32 v2, s2, v16                                 // 0000000039D4: 76042002
	v_fmac_f32_e32 v3, s2, v17                                 // 0000000039D8: 76062202
	s_cmp_lt_i32 s0, 4                                         // 0000000039DC: BF048400
	s_waitcnt vmcnt(0)                                         // 0000000039E0: BF8C0F70
	v_fmac_f32_e32 v0, s3, v6                                  // 0000000039E4: 76000C03
	v_fmac_f32_e32 v1, s3, v7                                  // 0000000039E8: 76020E03
	v_fmac_f32_e32 v2, s3, v8                                  // 0000000039EC: 76041003
	v_fmac_f32_e32 v3, s3, v9                                  // 0000000039F0: 76061203
	s_cbranch_scc0 65465                                       // 0000000039F4: BF84FFB9 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0xdc>
	s_sub_i32 s14, 0, s7                                       // 0000000039F8: 818E0780
	s_cmp_ge_i32 s14, s15                                      // 0000000039FC: BF030F0E
	s_cbranch_scc1 34                                          // 000000003A00: BF850022 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0x28c>
	s_ashr_i32 s1, s14, 31                                     // 000000003A04: 90019F0E
	s_mov_b32 s0, s14                                          // 000000003A08: BE80000E
	s_lshl_b64 s[2:3], s[0:1], 2                               // 000000003A0C: 8E828200
	s_add_u32 s0, s18, s2                                      // 000000003A10: 80000212
	s_addc_u32 s1, s19, s3                                     // 000000003A14: 82010313
	s_add_u32 s2, s16, s2                                      // 000000003A18: 80020210
	s_addc_u32 s3, s17, s3                                     // 000000003A1C: 82030311
	s_load_dword s4, s[0:1], 0x0                               // 000000003A20: C0020100 00000000
	v_mov_b32_e32 v6, s8                                       // 000000003A28: 7E0C0208
	v_mov_b32_e32 v8, s13                                      // 000000003A2C: 7E10020D
	s_add_i32 s14, s14, 1                                      // 000000003A30: 810E810E
	s_add_u32 s0, s0, 4                                        // 000000003A34: 80008400
	s_waitcnt lgkmcnt(0)                                       // 000000003A38: BF8CC07F
	v_mad_i64_i32 v[6:7], s[4:5], s4, v6, v[4:5]               // 000000003A3C: D1E90406 04120C04
	s_load_dword s4, s[2:3], 0x0                               // 000000003A44: C0020101 00000000
	s_addc_u32 s1, s1, 0                                       // 000000003A4C: 82018001
	v_lshlrev_b64 v[6:7], 2, v[6:7]                            // 000000003A50: D28F0006 00020C82
	s_add_u32 s2, s2, 4                                        // 000000003A58: 80028402
	v_add_co_u32_e32 v6, vcc, s12, v6                          // 000000003A5C: 320C0C0C
	v_addc_co_u32_e32 v7, vcc, v8, v7, vcc                     // 000000003A60: 380E0F08
	global_load_dwordx4 v[6:9], v[6:7], off                    // 000000003A64: DC5C8000 067F0006
	s_addc_u32 s3, s3, 0                                       // 000000003A6C: 82038003
	s_cmp_lt_i32 s14, s15                                      // 000000003A70: BF040F0E
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003A74: BF8C0070
	v_fmac_f32_e32 v0, s4, v6                                  // 000000003A78: 76000C04
	v_fmac_f32_e32 v1, s4, v7                                  // 000000003A7C: 76020E04
	v_fmac_f32_e32 v2, s4, v8                                  // 000000003A80: 76041004
	v_fmac_f32_e32 v3, s4, v9                                  // 000000003A84: 76061204
	s_cbranch_scc1 65509                                       // 000000003A88: BF85FFE5 <_ZN14diag_variant_b12_GLOBAL__N_125csr_wave64_scalar_vector4EiiPKiS2_PKfS4_Pf+0x220>
	s_mul_hi_i32 s1, s6, s8                                    // 000000003A8C: 96810806
	s_mul_i32 s0, s6, s8                                       // 000000003A90: 92000806
	s_lshl_b64 s[0:1], s[0:1], 2                               // 000000003A94: 8E808200
	s_add_u32 s0, s10, s0                                      // 000000003A98: 8000000A
	v_lshlrev_b64 v[4:5], 2, v[4:5]                            // 000000003A9C: D28F0004 00020882
	s_addc_u32 s1, s11, s1                                     // 000000003AA4: 8201010B
	v_mov_b32_e32 v6, s1                                       // 000000003AA8: 7E0C0201
	v_add_co_u32_e32 v4, vcc, s0, v4                           // 000000003AAC: 32080800
	v_addc_co_u32_e32 v5, vcc, v6, v5, vcc                     // 000000003AB0: 380A0B06
	global_store_dwordx4 v[4:5], v[0:3], off                   // 000000003AB4: DC7C8000 007F0004
	s_endpgm                                                   // 000000003ABC: BF810000
		...

0000000000003b00 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf>:
	s_load_dwordx2 s[0:1], s[4:5], 0x0                         // 000000003B00: C0060002 00000000
	v_lshl_add_u32 v1, s6, 2, v1                               // 000000003B08: D1FD0001 04050406
	v_readfirstlane_b32 s2, v1                                 // 000000003B10: 7E040501
	s_waitcnt lgkmcnt(0)                                       // 000000003B14: BF8CC07F
	s_cmp_ge_u32 s2, s0                                        // 000000003B18: BF090002
	s_cbranch_scc1 176                                         // 000000003B1C: BF8500B0 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x2e0>
	s_mov_b32 s8, s7                                           // 000000003B20: BE880007
	s_mov_b32 s9, 0                                            // 000000003B24: BE890080
	s_lshl_b64 s[6:7], s[8:9], 9                               // 000000003B28: 8E868908
	v_lshlrev_b32_e32 v0, 2, v0                                // 000000003B2C: 24000082
	v_mov_b32_e32 v1, s7                                       // 000000003B30: 7E020207
	v_add_co_u32_e32 v8, vcc, s6, v0                           // 000000003B34: 32100006
	v_addc_co_u32_e32 v9, vcc, 0, v1, vcc                      // 000000003B38: 38120280
	s_ashr_i32 s7, s1, 31                                      // 000000003B3C: 90079F01
	s_mov_b32 s6, s1                                           // 000000003B40: BE860001
	v_cmp_gt_u64_e32 vcc, s[6:7], v[8:9]                       // 000000003B44: 7DD81006
	s_and_saveexec_b64 s[0:1], vcc                             // 000000003B48: BE80206A
	s_cbranch_execz 164                                        // 000000003B4C: BF8800A4 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x2e0>
	s_load_dwordx2 s[0:1], s[4:5], 0x8                         // 000000003B50: C0060002 00000008
	s_load_dwordx2 s[8:9], s[4:5], 0x28                        // 000000003B58: C0060202 00000028
	s_ashr_i32 s3, s2, 31                                      // 000000003B60: 90039F02
	s_lshl_b64 s[10:11], s[2:3], 2                             // 000000003B64: 8E8A8202
	v_add_co_u32_e32 v0, vcc, 0x100, v8                        // 000000003B68: 320010FF 00000100
	s_waitcnt lgkmcnt(0)                                       // 000000003B70: BF8CC07F
	s_add_u32 s0, s0, s10                                      // 000000003B74: 80000A00
	s_addc_u32 s1, s1, s11                                     // 000000003B78: 82010B01
	s_load_dwordx2 s[10:11], s[0:1], 0x0                       // 000000003B7C: C0060280 00000000
	v_addc_co_u32_e32 v1, vcc, 0, v9, vcc                      // 000000003B84: 38021280
	v_cmp_gt_u64_e32 vcc, s[6:7], v[0:1]                       // 000000003B88: 7DD80006
	v_cmp_le_u64_e64 s[0:1], s[6:7], v[0:1]                    // 000000003B8C: D0EB0000 00020006
	v_mov_b32_e32 v7, 0                                        // 000000003B94: 7E0E0280
	s_waitcnt lgkmcnt(0)                                       // 000000003B98: BF8CC07F
	s_cmp_ge_i32 s10, s11                                      // 000000003B9C: BF030B0A
	v_mov_b32_e32 v6, 0                                        // 000000003BA0: 7E0C0280
	v_mov_b32_e32 v5, 0                                        // 000000003BA4: 7E0A0280
	v_mov_b32_e32 v4, 0                                        // 000000003BA8: 7E080280
	v_mov_b32_e32 v3, 0                                        // 000000003BAC: 7E060280
	v_mov_b32_e32 v2, v7                                       // 000000003BB0: 7E040307
	v_mov_b32_e32 v1, v7                                       // 000000003BB4: 7E020307
	v_mov_b32_e32 v0, v7                                       // 000000003BB8: 7E000307
	s_cbranch_scc1 118                                         // 000000003BBC: BF850076 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x298>
	s_load_dwordx2 s[16:17], s[4:5], 0x10                      // 000000003BC0: C0060402 00000010
	s_load_dwordx2 s[14:15], s[4:5], 0x18                      // 000000003BC8: C0060382 00000018
	s_load_dwordx2 s[12:13], s[4:5], 0x20                      // 000000003BD0: C0060302 00000020
	s_and_saveexec_b64 s[4:5], s[0:1]                          // 000000003BD8: BE842000
	s_xor_b64 s[4:5], exec, s[4:5]                             // 000000003BDC: 8884047E
	s_cbranch_execz 47                                         // 000000003BE0: BF88002F <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x1a0>
	v_lshlrev_b64 v[0:1], 2, v[8:9]                            // 000000003BE4: D28F0000 00021082
	s_waitcnt lgkmcnt(0)                                       // 000000003BEC: BF8CC07F
	v_mov_b32_e32 v2, s13                                      // 000000003BF0: 7E04020D
	v_add_co_u32_e64 v4, s[0:1], s12, v0                       // 000000003BF4: D1190004 0002000C
	v_addc_co_u32_e64 v5, s[0:1], v2, v1, s[0:1]               // 000000003BFC: D11C0005 00020302
	s_ashr_i32 s1, s10, 31                                     // 000000003C04: 90019F0A
	s_mov_b32 s0, s10                                          // 000000003C08: BE80000A
	s_lshl_b64 s[0:1], s[0:1], 2                               // 000000003C0C: 8E808200
	s_add_u32 s18, s16, s0                                     // 000000003C10: 80120010
	s_addc_u32 s19, s17, s1                                    // 000000003C14: 82130111
	s_add_u32 s20, s14, s0                                     // 000000003C18: 8014000E
	v_mov_b32_e32 v0, 0                                        // 000000003C1C: 7E000280
	s_addc_u32 s21, s15, s1                                    // 000000003C20: 8215010F
	v_mov_b32_e32 v1, v0                                       // 000000003C24: 7E020300
	v_mov_b32_e32 v2, v0                                       // 000000003C28: 7E040300
	v_mov_b32_e32 v3, v0                                       // 000000003C2C: 7E060300
	s_mov_b32 s3, s10                                          // 000000003C30: BE83000A
	s_load_dword s0, s[18:19], 0x0                             // 000000003C34: C0020009 00000000
	s_add_i32 s3, s3, 1                                        // 000000003C3C: 81038103
	s_waitcnt lgkmcnt(0)                                       // 000000003C40: BF8CC07F
	s_mul_hi_i32 s1, s0, s6                                    // 000000003C44: 96810600
	s_mul_i32 s0, s0, s6                                       // 000000003C48: 92000600
	s_lshl_b64 s[0:1], s[0:1], 2                               // 000000003C4C: 8E808200
	v_mov_b32_e32 v7, s1                                       // 000000003C50: 7E0E0201
	v_add_co_u32_e64 v6, s[0:1], s0, v4                        // 000000003C54: D1190006 00020800
	v_addc_co_u32_e64 v7, s[0:1], v5, v7, s[0:1]               // 000000003C5C: D11C0007 00020F05
	global_load_dwordx4 v[10:13], v[6:7], off                  // 000000003C64: DC5C8000 0A7F0006
	s_load_dword s0, s[20:21], 0x0                             // 000000003C6C: C002000A 00000000
	s_add_u32 s18, s18, 4                                      // 000000003C74: 80128412
	s_addc_u32 s19, s19, 0                                     // 000000003C78: 82138013
	s_add_u32 s20, s20, 4                                      // 000000003C7C: 80148414
	s_addc_u32 s21, s21, 0                                     // 000000003C80: 82158015
	s_cmp_ge_i32 s3, s11                                       // 000000003C84: BF030B03
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000003C88: BF8C0070
	v_fmac_f32_e32 v0, s0, v10                                 // 000000003C8C: 76001400
	v_fmac_f32_e32 v1, s0, v11                                 // 000000003C90: 76021600
	v_fmac_f32_e32 v2, s0, v12                                 // 000000003C94: 76041800
	v_fmac_f32_e32 v3, s0, v13                                 // 000000003C98: 76061A00
	s_cbranch_scc0 65509                                       // 000000003C9C: BF84FFE5 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x134>
	s_or_saveexec_b64 s[4:5], s[4:5]                           // 000000003CA0: BE842104
	v_mov_b32_e32 v4, 0                                        // 000000003CA4: 7E080280
	v_mov_b32_e32 v5, 0                                        // 000000003CA8: 7E0A0280
	v_mov_b32_e32 v6, 0                                        // 000000003CAC: 7E0C0280
	v_mov_b32_e32 v7, 0                                        // 000000003CB0: 7E0E0280
	s_xor_b64 exec, exec, s[4:5]                               // 000000003CB4: 88FE047E
	s_cbranch_execz 54                                         // 000000003CB8: BF880036 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x294>
	s_ashr_i32 s1, s10, 31                                     // 000000003CBC: 90019F0A
	s_mov_b32 s0, s10                                          // 000000003CC0: BE80000A
	s_lshl_b64 s[0:1], s[0:1], 2                               // 000000003CC4: 8E808200
	s_waitcnt lgkmcnt(0)                                       // 000000003CC8: BF8CC07F
	s_add_u32 s16, s16, s0                                     // 000000003CCC: 80100010
	s_addc_u32 s17, s17, s1                                    // 000000003CD0: 82110111
	s_add_u32 s14, s14, s0                                     // 000000003CD4: 800E000E
	v_mov_b32_e32 v0, 0                                        // 000000003CD8: 7E000280
	v_lshlrev_b64 v[10:11], 2, v[8:9]                          // 000000003CDC: D28F000A 00021082
	s_addc_u32 s15, s15, s1                                    // 000000003CE4: 820F010F
	v_mov_b32_e32 v1, v0                                       // 000000003CE8: 7E020300
	v_mov_b32_e32 v2, v0                                       // 000000003CEC: 7E040300
	v_mov_b32_e32 v3, v0                                       // 000000003CF0: 7E060300
	v_mov_b32_e32 v4, v0                                       // 000000003CF4: 7E080300
	v_mov_b32_e32 v5, v0                                       // 000000003CF8: 7E0A0300
	v_mov_b32_e32 v6, v0                                       // 000000003CFC: 7E0C0300
	v_mov_b32_e32 v7, v0                                       // 000000003D00: 7E0E0300
	s_load_dword s0, s[16:17], 0x0                             // 000000003D04: C0020008 00000000
	s_waitcnt lgkmcnt(0)                                       // 000000003D0C: BF8CC07F
	s_mul_hi_i32 s1, s0, s6                                    // 000000003D10: 96810600
	s_mul_i32 s0, s0, s6                                       // 000000003D14: 92000600
	s_lshl_b64 s[0:1], s[0:1], 2                               // 000000003D18: 8E808200
	s_add_u32 s0, s12, s0                                      // 000000003D1C: 8000000C
	s_addc_u32 s1, s13, s1                                     // 000000003D20: 8201010D
	v_mov_b32_e32 v12, s1                                      // 000000003D24: 7E180201
	v_add_co_u32_e64 v20, s[0:1], s0, v10                      // 000000003D28: D1190014 00021400
	v_addc_co_u32_e64 v21, s[0:1], v12, v11, s[0:1]            // 000000003D30: D11C0015 0002170C
	global_load_dwordx4 v[12:15], v[20:21], off offset:1024    // 000000003D38: DC5C8400 0C7F0014
	global_load_dwordx4 v[16:19], v[20:21], off                // 000000003D40: DC5C8000 107F0014
	s_load_dword s0, s[14:15], 0x0                             // 000000003D48: C0020007 00000000
	s_add_i32 s10, s10, 1                                      // 000000003D50: 810A810A
	s_add_u32 s16, s16, 4                                      // 000000003D54: 80108410
	s_addc_u32 s17, s17, 0                                     // 000000003D58: 82118011
	s_add_u32 s14, s14, 4                                      // 000000003D5C: 800E840E
	s_addc_u32 s15, s15, 0                                     // 000000003D60: 820F800F
	s_cmp_ge_i32 s10, s11                                      // 000000003D64: BF030B0A
	s_waitcnt vmcnt(1) lgkmcnt(0)                              // 000000003D68: BF8C0071
	v_fmac_f32_e32 v4, s0, v12                                 // 000000003D6C: 76081800
	v_fmac_f32_e32 v5, s0, v13                                 // 000000003D70: 760A1A00
	v_fmac_f32_e32 v6, s0, v14                                 // 000000003D74: 760C1C00
	v_fmac_f32_e32 v7, s0, v15                                 // 000000003D78: 760E1E00
	s_waitcnt vmcnt(0)                                         // 000000003D7C: BF8C0F70
	v_fmac_f32_e32 v0, s0, v16                                 // 000000003D80: 76002000
	v_fmac_f32_e32 v1, s0, v17                                 // 000000003D84: 76022200
	v_fmac_f32_e32 v2, s0, v18                                 // 000000003D88: 76042400
	v_fmac_f32_e32 v3, s0, v19                                 // 000000003D8C: 76062600
	s_cbranch_scc0 65500                                       // 000000003D90: BF84FFDC <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x204>
	s_or_b64 exec, exec, s[4:5]                                // 000000003D94: 87FE047E
	s_mul_hi_i32 s1, s2, s6                                    // 000000003D98: 96810602
	s_mul_i32 s0, s2, s6                                       // 000000003D9C: 92000602
	s_lshl_b64 s[0:1], s[0:1], 2                               // 000000003DA0: 8E808200
	s_add_u32 s0, s8, s0                                       // 000000003DA4: 80000008
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 000000003DA8: D28F0008 00021082
	s_addc_u32 s1, s9, s1                                      // 000000003DB0: 82010109
	v_mov_b32_e32 v10, s1                                      // 000000003DB4: 7E140201
	v_add_co_u32_e64 v8, s[0:1], s0, v8                        // 000000003DB8: D1190008 00021000
	v_addc_co_u32_e64 v9, s[0:1], v10, v9, s[0:1]              // 000000003DC0: D11C0009 0002130A
	global_store_dwordx4 v[8:9], v[0:3], off                   // 000000003DC8: DC7C8000 007F0008
	s_and_b64 exec, exec, vcc                                  // 000000003DD0: 86FE6A7E
	s_cbranch_execz 2                                          // 000000003DD4: BF880002 <_ZN14diag_variant_b12_GLOBAL__N_123csr_wave64_scalar_dual4EiiPKiS2_PKfS4_Pf+0x2e0>
	global_store_dwordx4 v[8:9], v[4:7], off offset:1024       // 000000003DD8: DC7C8400 007F0408
	s_endpgm                                                   // 000000003DE0: BF810000
		...

0000000000003e00 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf>:
	s_load_dwordx2 s[2:3], s[4:5], 0x0                         // 000000003E00: C0060082 00000000
	v_lshl_add_u32 v1, s6, 2, v1                               // 000000003E08: D1FD0001 04050406
	v_readfirstlane_b32 s8, v1                                 // 000000003E10: 7E100501
	s_ashr_i32 s9, s8, 31                                      // 000000003E14: 90099F08
	s_mov_b32 s11, s9                                          // 000000003E18: BE8B0009
	s_waitcnt lgkmcnt(0)                                       // 000000003E1C: BF8CC07F
	s_ashr_i32 s1, s2, 31                                      // 000000003E20: 90019F02
	s_add_u32 s6, s2, 3                                        // 000000003E24: 80068302
	s_addc_u32 s7, s1, 0                                       // 000000003E28: 82078001
	s_lshr_b64 s[16:17], s[6:7], 1                             // 000000003E2C: 8F908106
	s_and_b32 s16, s16, -2                                     // 000000003E30: 8610C210
	v_mov_b32_e32 v1, s16                                      // 000000003E34: 7E020210
	s_and_b32 s10, s8, -2                                      // 000000003E38: 860AC208
	v_mov_b32_e32 v2, s17                                      // 000000003E3C: 7E040211
	v_cmp_ge_u64_e32 vcc, s[10:11], v[1:2]                     // 000000003E40: 7DDC020A
	s_cbranch_vccnz 786                                        // 000000003E44: BF870312 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0xc90>
	v_lshlrev_b32_e32 v8, 2, v0                                // 000000003E48: 24100082
	v_cmp_gt_u32_e32 vcc, s3, v8                               // 000000003E4C: 7D981003
	s_and_saveexec_b64 s[6:7], vcc                             // 000000003E50: BE86206A
	s_cbranch_execz 782                                        // 000000003E54: BF88030E <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0xc90>
	s_mov_b32 s0, s2                                           // 000000003E58: BE800002
	s_add_u32 s14, s10, s16                                    // 000000003E5C: 800E100A
	s_load_dwordx2 s[6:7], s[4:5], 0x8                         // 000000003E60: C0060182 00000008
	s_load_dwordx2 s[12:13], s[4:5], 0x10                      // 000000003E68: C0060302 00000010
	s_addc_u32 s15, s11, s17                                   // 000000003E70: 820F110B
	v_mov_b32_e32 v0, s0                                       // 000000003E74: 7E000200
	s_or_b32 s18, s14, 1                                       // 000000003E78: 8712810E
	s_mov_b32 s19, s15                                         // 000000003E7C: BE93000F
	v_mov_b32_e32 v1, s1                                       // 000000003E80: 7E020201
	v_cmp_ge_u64_e32 vcc, s[18:19], v[0:1]                     // 000000003E84: 7DDC0012
	s_mov_b64 s[30:31], 0                                      // 000000003E88: BE9E0180
	s_cbranch_vccnz 123                                        // 000000003E8C: BF87007B <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x27c>
	s_lshl_b64 s[18:19], s[10:11], 2                           // 000000003E90: 8E92820A
	s_waitcnt lgkmcnt(0)                                       // 000000003E94: BF8CC07F
	s_add_u32 s22, s6, s18                                     // 000000003E98: 80161206
	s_addc_u32 s23, s7, s19                                    // 000000003E9C: 82171307
	s_lshl_b64 s[18:19], s[8:9], 2                             // 000000003EA0: 8E928208
	s_or_b32 s2, s18, 4                                        // 000000003EA4: 87028412
	s_add_u32 s24, s6, s2                                      // 000000003EA8: 80180206
	s_addc_u32 s25, s7, s19                                    // 000000003EAC: 82191307
	s_load_dword s20, s[22:23], 0x0                            // 000000003EB0: C002050B 00000000
	s_load_dword s18, s[24:25], 0x0                            // 000000003EB8: C002048C 00000000
	s_mov_b64 s[30:31], 0                                      // 000000003EC0: BE9E0180
	s_waitcnt lgkmcnt(0)                                       // 000000003EC4: BF8CC07F
	s_sub_i32 s2, s18, s20                                     // 000000003EC8: 81821412
	s_cmp_lt_i32 s2, 4                                         // 000000003ECC: BF048402
	s_cbranch_scc1 106                                         // 000000003ED0: BF85006A <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x27c>
	s_load_dword s19, s[22:23], 0x8                            // 000000003ED4: C00204CB 00000008
	s_mov_b64 s[30:31], 0                                      // 000000003EDC: BE9E0180
	s_waitcnt lgkmcnt(0)                                       // 000000003EE0: BF8CC07F
	s_sub_i32 s19, s19, s18                                    // 000000003EE4: 81931213
	s_cmp_lg_u32 s2, s19                                       // 000000003EE8: BF071302
	s_cbranch_scc1 99                                          // 000000003EEC: BF850063 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x27c>
	s_lshl_b64 s[16:17], s[16:17], 2                           // 000000003EF0: 8E908210
	s_add_u32 s22, s22, s16                                    // 000000003EF4: 80161016
	s_addc_u32 s23, s23, s17                                   // 000000003EF8: 82171117
	s_load_dwordx2 s[16:17], s[22:23], 0x0                     // 000000003EFC: C006040B 00000000
	s_load_dword s2, s[22:23], 0x8                             // 000000003F04: C002008B 00000008
	s_mov_b64 s[30:31], 0                                      // 000000003F0C: BE9E0180
	s_waitcnt lgkmcnt(0)                                       // 000000003F10: BF8CC07F
	s_sub_i32 s19, s17, s16                                    // 000000003F14: 81931011
	s_cmp_gt_i32 s19, 3                                        // 000000003F18: BF028313
	s_cselect_b64 s[22:23], -1, 0                              // 000000003F1C: 859680C1
	s_sub_i32 s2, s2, s17                                      // 000000003F20: 81821102
	s_cmp_eq_u32 s19, s2                                       // 000000003F24: BF060213
	s_cselect_b64 s[24:25], -1, 0                              // 000000003F28: 859880C1
	s_and_b64 s[22:23], s[22:23], s[24:25]                     // 000000003F2C: 86961816
	s_andn2_b64 vcc, exec, s[22:23]                            // 000000003F30: 89EA167E
	s_cbranch_vccnz 81                                         // 000000003F34: BF870051 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x27c>
	s_ashr_i32 s21, s20, 31                                    // 000000003F38: 90159F14
	s_lshl_b64 s[20:21], s[20:21], 2                           // 000000003F3C: 8E948214
	s_add_u32 s20, s12, s20                                    // 000000003F40: 8014140C
	s_addc_u32 s21, s13, s21                                   // 000000003F44: 8215150D
	s_ashr_i32 s19, s18, 31                                    // 000000003F48: 90139F12
	s_lshl_b64 s[18:19], s[18:19], 2                           // 000000003F4C: 8E928212
	s_add_u32 s18, s12, s18                                    // 000000003F50: 8012120C
	s_addc_u32 s19, s13, s19                                   // 000000003F54: 8213130D
	s_load_dword s2, s[20:21], 0x0                             // 000000003F58: C002008A 00000000
	s_load_dword s22, s[18:19], 0x0                            // 000000003F60: C0020589 00000000
	s_mov_b64 s[30:31], 0                                      // 000000003F68: BE9E0180
	s_waitcnt lgkmcnt(0)                                       // 000000003F6C: BF8CC07F
	s_cmp_lg_u32 s2, s22                                       // 000000003F70: BF071602
	s_cbranch_scc1 65                                          // 000000003F74: BF850041 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x27c>
	s_load_dword s2, s[20:21], 0x4                             // 000000003F78: C002008A 00000004
	s_load_dword s22, s[18:19], 0x4                            // 000000003F80: C0020589 00000004
	s_mov_b64 s[30:31], 0                                      // 000000003F88: BE9E0180
	s_waitcnt lgkmcnt(0)                                       // 000000003F8C: BF8CC07F
	s_cmp_lg_u32 s2, s22                                       // 000000003F90: BF071602
	s_cbranch_scc1 57                                          // 000000003F94: BF850039 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x27c>
	s_load_dword s2, s[20:21], 0x8                             // 000000003F98: C002008A 00000008
	s_load_dword s22, s[18:19], 0x8                            // 000000003FA0: C0020589 00000008
	s_mov_b64 s[30:31], 0                                      // 000000003FA8: BE9E0180
	s_waitcnt lgkmcnt(0)                                       // 000000003FAC: BF8CC07F
	s_cmp_lg_u32 s2, s22                                       // 000000003FB0: BF071602
	s_cbranch_scc1 49                                          // 000000003FB4: BF850031 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x27c>
	s_load_dword s2, s[20:21], 0xc                             // 000000003FB8: C002008A 0000000C
	s_load_dword s22, s[18:19], 0xc                            // 000000003FC0: C0020589 0000000C
	s_mov_b64 s[30:31], 0                                      // 000000003FC8: BE9E0180
	s_waitcnt lgkmcnt(0)                                       // 000000003FCC: BF8CC07F
	s_cmp_lg_u32 s2, s22                                       // 000000003FD0: BF071602
	s_cbranch_scc1 41                                          // 000000003FD4: BF850029 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x27c>
	s_ashr_i32 s19, s16, 31                                    // 000000003FD8: 90139F10
	s_mov_b32 s18, s16                                         // 000000003FDC: BE920010
	s_lshl_b64 s[18:19], s[18:19], 2                           // 000000003FE0: 8E928212
	s_add_u32 s18, s12, s18                                    // 000000003FE4: 8012120C
	s_addc_u32 s19, s13, s19                                   // 000000003FE8: 8213130D
	s_ashr_i32 s21, s17, 31                                    // 000000003FEC: 90159F11
	s_mov_b32 s20, s17                                         // 000000003FF0: BE940011
	s_lshl_b64 s[16:17], s[20:21], 2                           // 000000003FF4: 8E908214
	s_add_u32 s16, s12, s16                                    // 000000003FF8: 8010100C
	s_addc_u32 s17, s13, s17                                   // 000000003FFC: 8211110D
	s_load_dword s2, s[18:19], 0x0                             // 000000004000: C0020089 00000000
	s_load_dword s20, s[16:17], 0x0                            // 000000004008: C0020508 00000000
	s_mov_b64 s[30:31], 0                                      // 000000004010: BE9E0180
	s_waitcnt lgkmcnt(0)                                       // 000000004014: BF8CC07F
	s_cmp_lg_u32 s2, s20                                       // 000000004018: BF071402
	s_cbranch_scc1 23                                          // 00000000401C: BF850017 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x27c>
	s_load_dword s2, s[18:19], 0x4                             // 000000004020: C0020089 00000004
	s_load_dword s20, s[16:17], 0x4                            // 000000004028: C0020508 00000004
	s_mov_b64 s[30:31], 0                                      // 000000004030: BE9E0180
	s_waitcnt lgkmcnt(0)                                       // 000000004034: BF8CC07F
	s_cmp_lg_u32 s2, s20                                       // 000000004038: BF071402
	s_cbranch_scc1 15                                          // 00000000403C: BF85000F <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x27c>
	s_load_dword s2, s[18:19], 0x8                             // 000000004040: C0020089 00000008
	s_load_dword s20, s[16:17], 0x8                            // 000000004048: C0020508 00000008
	s_mov_b64 s[30:31], 0                                      // 000000004050: BE9E0180
	s_waitcnt lgkmcnt(0)                                       // 000000004054: BF8CC07F
	s_cmp_lg_u32 s2, s20                                       // 000000004058: BF071402
	s_cbranch_scc1 7                                           // 00000000405C: BF850007 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x27c>
	s_load_dword s2, s[18:19], 0xc                             // 000000004060: C0020089 0000000C
	s_load_dword s20, s[16:17], 0xc                            // 000000004068: C0020508 0000000C
	s_waitcnt lgkmcnt(0)                                       // 000000004070: BF8CC07F
	s_cmp_eq_u32 s2, s20                                       // 000000004074: BF061402
	s_cselect_b64 s[30:31], -1, 0                              // 000000004078: 859E80C1
	s_and_b32 s26, s8, 1                                       // 00000000407C: 861A8108
	s_mov_b32 s27, 0                                           // 000000004080: BE9B0080
	s_cmp_eq_u64 s[26:27], 0                                   // 000000004084: BF12801A
	s_cselect_b32 s2, s10, s14                                 // 000000004088: 85020E0A
	s_cselect_b32 s16, s11, s15                                // 00000000408C: 85100F0B
	s_and_b64 s[10:11], s[30:31], exec                         // 000000004090: 868A7E1E
	v_mov_b32_e32 v0, s0                                       // 000000004094: 7E000200
	s_cselect_b32 s17, s16, s9                                 // 000000004098: 85110910
	s_cselect_b32 s16, s2, s8                                  // 00000000409C: 85100802
	v_mov_b32_e32 v1, s1                                       // 0000000040A0: 7E020201
	v_cmp_ge_u64_e32 vcc, s[16:17], v[0:1]                     // 0000000040A4: 7DDC0010
	s_cbranch_vccnz 633                                        // 0000000040A8: BF870279 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0xc90>
	s_add_u32 s2, s16, 1                                       // 0000000040AC: 80028110
	s_addc_u32 s18, s17, 0                                     // 0000000040B0: 82128011
	s_or_b64 s[8:9], s[14:15], s[26:27]                        // 0000000040B4: 87881A0E
	s_and_b64 s[10:11], s[30:31], exec                         // 0000000040B8: 868A7E1E
	s_cselect_b32 s15, s18, s9                                 // 0000000040BC: 850F0912
	s_cselect_b32 s14, s2, s8                                  // 0000000040C0: 850E0802
	s_lshl_b64 s[8:9], s[16:17], 2                             // 0000000040C4: 8E888210
	s_waitcnt lgkmcnt(0)                                       // 0000000040C8: BF8CC07F
	s_add_u32 s8, s6, s8                                       // 0000000040CC: 80080806
	s_addc_u32 s9, s7, s9                                      // 0000000040D0: 82090907
	s_load_dwordx2 s[22:23], s[4:5], 0x18                      // 0000000040D4: C0060582 00000018
	s_load_dwordx2 s[24:25], s[4:5], 0x20                      // 0000000040DC: C0060602 00000020
	v_mov_b32_e32 v0, s0                                       // 0000000040E4: 7E000200
	s_load_dwordx2 s[28:29], s[8:9], 0x0                       // 0000000040E8: C0060704 00000000
	v_mov_b32_e32 v1, s1                                       // 0000000040F0: 7E020201
	v_cmp_ge_u64_e32 vcc, s[14:15], v[0:1]                     // 0000000040F4: 7DDC000E
	v_cmp_lt_u64_e64 s[0:1], s[14:15], v[0:1]                  // 0000000040F8: D0E90000 0002000E
	s_mov_b32 s21, s27                                         // 000000004100: BE95001B
	s_cbranch_vccnz 7                                          // 000000004104: BF870007 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x324>
	s_lshl_b64 s[8:9], s[14:15], 2                             // 000000004108: 8E88820E
	s_add_u32 s6, s6, s8                                       // 00000000410C: 80060806
	s_addc_u32 s7, s7, s9                                      // 000000004110: 82070907
	s_load_dwordx2 s[20:21], s[6:7], 0x0                       // 000000004114: C0060503 00000000
	s_waitcnt lgkmcnt(0)                                       // 00000000411C: BF8CC07F
	s_mov_b32 s27, s20                                         // 000000004120: BE9B0014
	s_load_dwordx2 s[18:19], s[4:5], 0x28                      // 000000004124: C0060482 00000028
	s_ashr_i32 s33, s3, 31                                     // 00000000412C: 90219F03
	s_waitcnt lgkmcnt(0)                                       // 000000004130: BF8CC07F
	s_sub_i32 s40, s29, s28                                    // 000000004134: 81A81C1D
	s_sub_i32 s26, s21, s27                                    // 000000004138: 819A1B15
	s_mov_b32 s4, 0                                            // 00000000413C: BE840080
	s_cmp_eq_u32 s40, s26                                      // 000000004140: BF061A28
	s_mov_b32 s5, s4                                           // 000000004144: BE850004
	s_mov_b32 s6, s4                                           // 000000004148: BE860004
	s_mov_b32 s7, s4                                           // 00000000414C: BE870004
	v_mov_b32_e32 v0, s4                                       // 000000004150: 7E000204
	s_mov_b32 s20, s3                                          // 000000004154: BE940003
	s_cselect_b64 s[2:3], -1, 0                                // 000000004158: 858280C1
	v_mov_b32_e32 v3, s7                                       // 00000000415C: 7E060207
	s_and_b64 s[2:3], s[30:31], s[2:3]                         // 000000004160: 8682021E
	v_mov_b32_e32 v1, s5                                       // 000000004164: 7E020205
	v_mov_b32_e32 v2, s6                                       // 000000004168: 7E040206
	v_mov_b32_e32 v7, v3                                       // 00000000416C: 7E0E0303
	v_mov_b32_e32 v9, 0                                        // 000000004170: 7E120280
	s_mov_b64 s[8:9], -1                                       // 000000004174: BE8801C1
	s_andn2_b64 vcc, exec, s[2:3]                              // 000000004178: 89EA027E
	v_mov_b32_e32 v6, v2                                       // 00000000417C: 7E0C0302
	v_mov_b32_e32 v5, v1                                       // 000000004180: 7E0A0301
	v_mov_b32_e32 v4, v0                                       // 000000004184: 7E080300
	s_cbranch_vccnz 252                                        // 000000004188: BF8700FC <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x77c>
	v_mov_b32_e32 v0, s4                                       // 00000000418C: 7E000204
	v_mov_b32_e32 v3, s7                                       // 000000004190: 7E060207
	v_mov_b32_e32 v1, s5                                       // 000000004194: 7E020205
	v_mov_b32_e32 v2, s6                                       // 000000004198: 7E040206
	v_mov_b32_e32 v7, v3                                       // 00000000419C: 7E0E0303
	s_mov_b64 s[34:35], 0                                      // 0000000041A0: BEA20180
	s_cmp_lt_i32 s40, 4                                        // 0000000041A4: BF048428
	v_mov_b32_e32 v6, v2                                       // 0000000041A8: 7E0C0302
	v_mov_b32_e32 v5, v1                                       // 0000000041AC: 7E0A0301
	v_mov_b32_e32 v4, v0                                       // 0000000041B0: 7E080300
	s_mov_b32 s2, s28                                          // 0000000041B4: BE82001C
	s_mov_b32 s30, s27                                         // 0000000041B8: BE9E001B
	s_cbranch_scc1 159                                         // 0000000041BC: BF85009F <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x63c>
	s_ashr_i32 s3, s28, 31                                     // 0000000041C0: 90039F1C
	s_mov_b32 s2, s28                                          // 0000000041C4: BE82001C
	s_lshl_b64 s[4:5], s[2:3], 2                               // 0000000041C8: 8E848202
	s_add_u32 s3, s22, s4                                      // 0000000041CC: 80030416
	s_addc_u32 s31, s23, s5                                    // 0000000041D0: 821F0517
	s_ashr_i32 s7, s27, 31                                     // 0000000041D4: 90079F1B
	s_mov_b32 s6, s27                                          // 0000000041D8: BE86001B
	s_lshl_b64 s[6:7], s[6:7], 2                               // 0000000041DC: 8E868206
	s_add_u32 s41, s12, s6                                     // 0000000041E0: 8029060C
	s_addc_u32 s42, s13, s7                                    // 0000000041E4: 822A070D
	v_lshlrev_b64 v[0:1], 2, v[8:9]                            // 0000000041E8: D28F0000 00021082
	s_add_u32 s43, s12, s4                                     // 0000000041F0: 802B040C
	s_addc_u32 s44, s13, s5                                    // 0000000041F4: 822C050D
	v_mov_b32_e32 v2, s25                                      // 0000000041F8: 7E040219
	v_add_co_u32_e32 v10, vcc, s24, v0                         // 0000000041FC: 32140018
	s_add_u32 s45, s22, s6                                     // 000000004200: 802D0616
	s_mov_b32 s4, 0                                            // 000000004204: BE840080
	v_addc_co_u32_e32 v11, vcc, v2, v1, vcc                    // 000000004208: 38160302
	s_addc_u32 s46, s23, s7                                    // 00000000420C: 822E0717
	s_mov_b32 s5, s4                                           // 000000004210: BE850004
	s_mov_b32 s6, s4                                           // 000000004214: BE860004
	s_mov_b32 s7, s4                                           // 000000004218: BE870004
	v_mov_b32_e32 v0, s4                                       // 00000000421C: 7E000204
	v_mov_b32_e32 v3, s7                                       // 000000004220: 7E060207
	v_mov_b32_e32 v1, s5                                       // 000000004224: 7E020205
	v_mov_b32_e32 v2, s6                                       // 000000004228: 7E040206
	v_mov_b32_e32 v7, v3                                       // 00000000422C: 7E0E0303
	s_mov_b64 s[34:35], 0                                      // 000000004230: BEA20180
	s_mov_b64 s[36:37], 0                                      // 000000004234: BEA40180
	s_mov_b32 s47, s40                                         // 000000004238: BEAF0028
	s_mov_b32 s30, s27                                         // 00000000423C: BE9E001B
	v_mov_b32_e32 v6, v2                                       // 000000004240: 7E0C0302
	v_mov_b32_e32 v5, v1                                       // 000000004244: 7E0A0301
	v_mov_b32_e32 v4, v0                                       // 000000004248: 7E080300
	s_branch 9                                                 // 00000000424C: BF820009 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x474>
	s_add_i32 s2, s2, 4                                        // 000000004250: 81028402
	s_add_i32 s30, s30, 4                                      // 000000004254: 811E841E
	s_add_u32 s36, s36, 16                                     // 000000004258: 80249024
	s_addc_u32 s37, s37, 0                                     // 00000000425C: 82258025
	s_add_i32 s47, s47, -4                                     // 000000004260: 812FC42F
	s_cmp_lt_i32 s47, 4                                        // 000000004264: BF04842F
	s_cselect_b64 s[38:39], -1, 0                              // 000000004268: 85A680C1
	s_andn2_b64 vcc, exec, s[38:39]                            // 00000000426C: 89EA267E
	s_cbranch_vccz 114                                         // 000000004270: BF860072 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x63c>
	s_add_u32 s10, s43, s36                                    // 000000004274: 800A242B
	s_addc_u32 s11, s44, s37                                   // 000000004278: 820B252C
	s_add_u32 s8, s41, s36                                     // 00000000427C: 80082429
	s_addc_u32 s9, s42, s37                                    // 000000004280: 8209252A
	s_load_dwordx4 s[4:7], s[10:11], 0x0                       // 000000004284: C00A0105 00000000
	s_load_dword s38, s[8:9], 0x0                              // 00000000428C: C0020984 00000000
	s_waitcnt lgkmcnt(0)                                       // 000000004294: BF8CC07F
	s_cmp_lg_u32 s4, s38                                       // 000000004298: BF072604
	s_mov_b64 s[38:39], -1                                     // 00000000429C: BEA601C1
	s_cbranch_scc1 98                                          // 0000000042A0: BF850062 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x62c>
	s_load_dword s10, s[8:9], 0x4                              // 0000000042A4: C0020284 00000004
	s_waitcnt lgkmcnt(0)                                       // 0000000042AC: BF8CC07F
	s_cmp_lg_u32 s5, s10                                       // 0000000042B0: BF070A05
	s_cbranch_scc1 93                                          // 0000000042B4: BF85005D <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x62c>
	s_load_dword s10, s[8:9], 0x8                              // 0000000042B8: C0020284 00000008
	s_waitcnt lgkmcnt(0)                                       // 0000000042C0: BF8CC07F
	s_cmp_lg_u32 s6, s10                                       // 0000000042C4: BF070A06
	s_cbranch_scc1 88                                          // 0000000042C8: BF850058 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x62c>
	s_load_dword s8, s[8:9], 0xc                               // 0000000042CC: C0020204 0000000C
	s_waitcnt lgkmcnt(0)                                       // 0000000042D4: BF8CC07F
	s_cmp_lg_u32 s7, s8                                        // 0000000042D8: BF070807
	s_cbranch_scc1 83                                          // 0000000042DC: BF850053 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x62c>
	s_add_u32 s8, s3, s36                                      // 0000000042E0: 80082403
	s_addc_u32 s9, s31, s37                                    // 0000000042E4: 8209251F
	s_add_u32 s48, s45, s36                                    // 0000000042E8: 8030242D
	s_mul_hi_i32 s11, s4, s20                                  // 0000000042EC: 968B1404
	s_mul_i32 s10, s4, s20                                     // 0000000042F0: 920A1404
	s_addc_u32 s49, s46, s37                                   // 0000000042F4: 8231252E
	s_lshl_b64 s[10:11], s[10:11], 2                           // 0000000042F8: 8E8A820A
	v_mov_b32_e32 v13, s11                                     // 0000000042FC: 7E1A020B
	v_add_co_u32_e32 v12, vcc, s10, v10                        // 000000004300: 3218140A
	v_addc_co_u32_e32 v13, vcc, v11, v13, vcc                  // 000000004304: 381A1B0B
	global_load_dwordx4 v[12:15], v[12:13], off                // 000000004308: DC5C8000 0C7F000C
	s_mul_hi_i32 s11, s5, s20                                  // 000000004310: 968B1405
	s_mul_i32 s10, s5, s20                                     // 000000004314: 920A1405
	s_lshl_b64 s[4:5], s[10:11], 2                             // 000000004318: 8E84820A
	v_mov_b32_e32 v17, s5                                      // 00000000431C: 7E220205
	v_add_co_u32_e32 v16, vcc, s4, v10                         // 000000004320: 32201404
	v_addc_co_u32_e32 v17, vcc, v11, v17, vcc                  // 000000004324: 3822230B
	global_load_dwordx4 v[16:19], v[16:17], off                // 000000004328: DC5C8000 107F0010
	s_mul_hi_i32 s5, s6, s20                                   // 000000004330: 96851406
	s_mul_i32 s4, s6, s20                                      // 000000004334: 92041406
	s_mul_hi_i32 s51, s7, s20                                  // 000000004338: 96B31407
	s_mul_i32 s50, s7, s20                                     // 00000000433C: 92321407
	s_lshl_b64 s[52:53], s[4:5], 2                             // 000000004340: 8EB48204
	s_load_dwordx4 s[8:11], s[8:9], 0x0                        // 000000004344: C00A0204 00000000
	v_mov_b32_e32 v20, s53                                     // 00000000434C: 7E280235
	s_load_dwordx4 s[4:7], s[48:49], 0x0                       // 000000004350: C00A0118 00000000
	s_lshl_b64 s[50:51], s[50:51], 2                           // 000000004358: 8EB28232
	v_mov_b32_e32 v21, s51                                     // 00000000435C: 7E2A0233
	s_waitcnt vmcnt(1) lgkmcnt(0)                              // 000000004360: BF8C0071
	v_fma_f32 v0, s8, v12, v0                                  // 000000004364: D1CB0000 04021808
	v_fma_f32 v4, s4, v12, v4                                  // 00000000436C: D1CB0004 04121804
	v_add_co_u32_e32 v12, vcc, s52, v10                        // 000000004374: 32181434
	v_fma_f32 v1, s8, v13, v1                                  // 000000004378: D1CB0001 04061A08
	v_fma_f32 v5, s4, v13, v5                                  // 000000004380: D1CB0005 04161A04
	v_addc_co_u32_e32 v13, vcc, v11, v20, vcc                  // 000000004388: 381A290B
	v_add_co_u32_e32 v20, vcc, s50, v10                        // 00000000438C: 32281432
	v_fma_f32 v2, s8, v14, v2                                  // 000000004390: D1CB0002 040A1C08
	v_fmac_f32_e32 v3, s8, v15                                 // 000000004398: 76061E08
	v_fma_f32 v6, s4, v14, v6                                  // 00000000439C: D1CB0006 041A1C04
	v_fmac_f32_e32 v7, s4, v15                                 // 0000000043A4: 760E1E04
	v_addc_co_u32_e32 v21, vcc, v11, v21, vcc                  // 0000000043A8: 382A2B0B
	global_load_dwordx4 v[12:15], v[12:13], off                // 0000000043AC: DC5C8000 0C7F000C
	s_waitcnt vmcnt(1)                                         // 0000000043B4: BF8C0F71
	v_fmac_f32_e32 v0, s9, v16                                 // 0000000043B8: 76002009
	v_fmac_f32_e32 v1, s9, v17                                 // 0000000043BC: 76022209
	v_fmac_f32_e32 v2, s9, v18                                 // 0000000043C0: 76042409
	v_fmac_f32_e32 v3, s9, v19                                 // 0000000043C4: 76062609
	v_fmac_f32_e32 v4, s5, v16                                 // 0000000043C8: 76082005
	v_fmac_f32_e32 v5, s5, v17                                 // 0000000043CC: 760A2205
	v_fmac_f32_e32 v6, s5, v18                                 // 0000000043D0: 760C2405
	v_fmac_f32_e32 v7, s5, v19                                 // 0000000043D4: 760E2605
	global_load_dwordx4 v[16:19], v[20:21], off                // 0000000043D8: DC5C8000 107F0014
	s_waitcnt vmcnt(1)                                         // 0000000043E0: BF8C0F71
	v_fmac_f32_e32 v0, s10, v12                                // 0000000043E4: 7600180A
	v_fmac_f32_e32 v1, s10, v13                                // 0000000043E8: 76021A0A
	v_fmac_f32_e32 v2, s10, v14                                // 0000000043EC: 76041C0A
	v_fmac_f32_e32 v3, s10, v15                                // 0000000043F0: 76061E0A
	v_fmac_f32_e32 v4, s6, v12                                 // 0000000043F4: 76081806
	v_fmac_f32_e32 v5, s6, v13                                 // 0000000043F8: 760A1A06
	v_fmac_f32_e32 v6, s6, v14                                 // 0000000043FC: 760C1C06
	v_fmac_f32_e32 v7, s6, v15                                 // 000000004400: 760E1E06
	s_waitcnt vmcnt(0)                                         // 000000004404: BF8C0F70
	v_fmac_f32_e32 v0, s11, v16                                // 000000004408: 7600200B
	v_fmac_f32_e32 v1, s11, v17                                // 00000000440C: 7602220B
	v_fmac_f32_e32 v2, s11, v18                                // 000000004410: 7604240B
	v_fmac_f32_e32 v3, s11, v19                                // 000000004414: 7606260B
	v_fmac_f32_e32 v4, s7, v16                                 // 000000004418: 76082007
	v_fmac_f32_e32 v5, s7, v17                                 // 00000000441C: 760A2207
	v_fmac_f32_e32 v6, s7, v18                                 // 000000004420: 760C2407
	v_fmac_f32_e32 v7, s7, v19                                 // 000000004424: 760E2607
	s_branch 65417                                             // 000000004428: BF82FF89 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x450>
	s_mov_b64 s[34:35], -1                                     // 00000000442C: BEA201C1
	s_cbranch_execz 65415                                      // 000000004430: BF88FF87 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x450>
	s_andn2_b64 vcc, exec, s[38:39]                            // 000000004434: 89EA267E
	s_cbranch_vccnz 65422                                      // 000000004438: BF87FF8E <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x474>
	s_mov_b64 s[8:9], -1                                       // 00000000443C: BE8801C1
	s_and_b64 vcc, exec, s[34:35]                              // 000000004440: 86EA227E
	s_cbranch_vccnz 77                                         // 000000004444: BF87004D <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x77c>
	s_cmp_ge_i32 s2, s29                                       // 000000004448: BF031D02
	s_mov_b64 s[8:9], 0                                        // 00000000444C: BE880180
	s_cbranch_scc1 74                                          // 000000004450: BF85004A <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x77c>
	v_lshlrev_b64 v[10:11], 2, v[8:9]                          // 000000004454: D28F000A 00021082
	v_mov_b32_e32 v12, s25                                     // 00000000445C: 7E180219
	v_add_co_u32_e32 v10, vcc, s24, v10                        // 000000004460: 32141418
	s_ashr_i32 s3, s2, 31                                      // 000000004464: 90039F02
	s_ashr_i32 s31, s30, 31                                    // 000000004468: 901F9F1E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 00000000446C: 3816170C
	s_lshl_b64 s[4:5], s[2:3], 2                               // 000000004470: 8E848202
	s_lshl_b64 s[6:7], s[30:31], 2                             // 000000004474: 8E86821E
	s_mov_b64 s[8:9], 0                                        // 000000004478: BE880180
	s_mov_b64 s[10:11], s[12:13]                               // 00000000447C: BE8A010C
	s_mov_b64 s[30:31], s[22:23]                               // 000000004480: BE9E0116
	s_branch 2                                                 // 000000004484: BF820002 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x690>
	s_andn2_b64 vcc, exec, s[34:35]                            // 000000004488: 89EA227E
	s_cbranch_vccz 59                                          // 00000000448C: BF86003B <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x77c>
	s_add_u32 s34, s10, s4                                     // 000000004490: 8022040A
	s_addc_u32 s35, s11, s5                                    // 000000004494: 8223050B
	s_add_u32 s36, s10, s6                                     // 000000004498: 8024060A
	s_addc_u32 s37, s11, s7                                    // 00000000449C: 8225070B
	s_load_dword s3, s[34:35], 0x0                             // 0000000044A0: C00200D1 00000000
	s_load_dword s38, s[36:37], 0x0                            // 0000000044A8: C0020992 00000000
	s_mov_b64 s[34:35], -1                                     // 0000000044B0: BEA201C1
	s_waitcnt lgkmcnt(0)                                       // 0000000044B4: BF8CC07F
	s_cmp_eq_u32 s3, s38                                       // 0000000044B8: BF062603
	s_cselect_b64 s[36:37], -1, 0                              // 0000000044BC: 85A480C1
	s_cmp_lg_u32 s3, s38                                       // 0000000044C0: BF072603
	s_cbranch_scc1 34                                          // 0000000044C4: BF850022 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x750>
	s_add_u32 s38, s30, s4                                     // 0000000044C8: 8026041E
	s_addc_u32 s39, s31, s5                                    // 0000000044CC: 8227051F
	s_add_u32 s42, s30, s6                                     // 0000000044D0: 802A061E
	s_mul_hi_i32 s45, s3, s20                                  // 0000000044D4: 96AD1403
	s_mul_i32 s44, s3, s20                                     // 0000000044D8: 922C1403
	s_addc_u32 s43, s31, s7                                    // 0000000044DC: 822B071F
	s_lshl_b64 s[44:45], s[44:45], 2                           // 0000000044E0: 8EAC822C
	v_mov_b32_e32 v13, s45                                     // 0000000044E4: 7E1A022D
	v_add_co_u32_e32 v12, vcc, s44, v10                        // 0000000044E8: 3218142C
	v_addc_co_u32_e32 v13, vcc, v11, v13, vcc                  // 0000000044EC: 381A1B0B
	global_load_dwordx4 v[12:15], v[12:13], off                // 0000000044F0: DC5C8000 0C7F000C
	s_load_dword s3, s[38:39], 0x0                             // 0000000044F8: C00200D3 00000000
	s_load_dword s41, s[42:43], 0x0                            // 000000004500: C0020A55 00000000
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000004508: BF8C0070
	v_fma_f32 v0, s3, v12, v0                                  // 00000000450C: D1CB0000 04021803
	v_fma_f32 v1, s3, v13, v1                                  // 000000004514: D1CB0001 04061A03
	v_fma_f32 v2, s3, v14, v2                                  // 00000000451C: D1CB0002 040A1C03
	v_fmac_f32_e32 v3, s3, v15                                 // 000000004524: 76061E03
	v_fma_f32 v4, s41, v12, v4                                 // 000000004528: D1CB0004 04121829
	v_fma_f32 v5, s41, v13, v5                                 // 000000004530: D1CB0005 04161A29
	v_fma_f32 v6, s41, v14, v6                                 // 000000004538: D1CB0006 041A1C29
	v_fmac_f32_e32 v7, s41, v15                                // 000000004540: 760E1E29
	s_andn2_b64 vcc, exec, s[36:37]                            // 000000004544: 89EA247E
	s_cbranch_vccnz 65487                                      // 000000004548: BF87FFCF <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x688>
	s_branch 3                                                 // 00000000454C: BF820003 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x75c>
	s_mov_b64 s[8:9], -1                                       // 000000004550: BE8801C1
	s_andn2_b64 vcc, exec, s[36:37]                            // 000000004554: 89EA247E
	s_cbranch_vccnz 65483                                      // 000000004558: BF87FFCB <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x688>
	s_add_i32 s2, s2, 1                                        // 00000000455C: 81028102
	s_add_u32 s30, s30, 4                                      // 000000004560: 801E841E
	s_addc_u32 s31, s31, 0                                     // 000000004564: 821F801F
	s_add_u32 s10, s10, 4                                      // 000000004568: 800A840A
	s_addc_u32 s11, s11, 0                                     // 00000000456C: 820B800B
	s_cmp_ge_i32 s2, s29                                       // 000000004570: BF031D02
	s_cselect_b64 s[34:35], -1, 0                              // 000000004574: 85A280C1
	s_branch 65475                                             // 000000004578: BF82FFC3 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x688>
	s_andn2_b64 vcc, exec, s[8:9]                              // 00000000457C: 89EA087E
	s_cbranch_vccnz 291                                        // 000000004580: BF870123 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0xc10>
	s_mov_b32 s4, 0                                            // 000000004584: BE840080
	s_mov_b32 s5, s4                                           // 000000004588: BE850004
	s_mov_b32 s6, s4                                           // 00000000458C: BE860004
	s_mov_b32 s7, s4                                           // 000000004590: BE870004
	v_mov_b32_e32 v0, s4                                       // 000000004594: 7E000204
	s_cmp_lt_i32 s40, 4                                        // 000000004598: BF048428
	v_mov_b32_e32 v1, s5                                       // 00000000459C: 7E020205
	v_mov_b32_e32 v2, s6                                       // 0000000045A0: 7E040206
	v_mov_b32_e32 v3, s7                                       // 0000000045A4: 7E060207
	s_cbranch_scc1 94                                          // 0000000045A8: BF85005E <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x924>
	v_lshlrev_b64 v[0:1], 2, v[8:9]                            // 0000000045AC: D28F0000 00021082
	v_mov_b32_e32 v2, s25                                      // 0000000045B4: 7E040219
	v_add_co_u32_e32 v4, vcc, s24, v0                          // 0000000045B8: 32080018
	v_addc_co_u32_e32 v5, vcc, v2, v1, vcc                     // 0000000045BC: 380A0302
	s_ashr_i32 s3, s28, 31                                     // 0000000045C0: 90039F1C
	s_mov_b32 s2, s28                                          // 0000000045C4: BE82001C
	v_mov_b32_e32 v0, s4                                       // 0000000045C8: 7E000204
	s_sub_i32 s38, 0, s28                                      // 0000000045CC: 81A61C80
	s_lshl_b64 s[30:31], s[2:3], 2                             // 0000000045D0: 8E9E8202
	v_mov_b32_e32 v1, s5                                       // 0000000045D4: 7E020205
	v_mov_b32_e32 v2, s6                                       // 0000000045D8: 7E040206
	v_mov_b32_e32 v3, s7                                       // 0000000045DC: 7E060207
	s_mov_b64 s[34:35], s[12:13]                               // 0000000045E0: BEA2010C
	s_mov_b64 s[36:37], s[22:23]                               // 0000000045E4: BEA40116
	s_add_u32 s2, s36, s30                                     // 0000000045E8: 80021E24
	s_addc_u32 s3, s37, s31                                    // 0000000045EC: 82031F25
	s_load_dwordx4 s[8:11], s[2:3], 0x0                        // 0000000045F0: C00A0201 00000000
	s_add_u32 s2, s34, s30                                     // 0000000045F8: 80021E22
	s_addc_u32 s3, s35, s31                                    // 0000000045FC: 82031F23
	s_load_dwordx4 s[4:7], s[2:3], 0x0                         // 000000004600: C00A0101 00000000
	s_add_i32 s38, s38, -4                                     // 000000004608: 8126C426
	s_waitcnt lgkmcnt(0)                                       // 00000000460C: BF8CC07F
	s_mul_hi_i32 s3, s4, s20                                   // 000000004610: 96831404
	s_mul_i32 s2, s4, s20                                      // 000000004614: 92021404
	s_mul_hi_i32 s41, s5, s20                                  // 000000004618: 96A91405
	s_mul_i32 s40, s5, s20                                     // 00000000461C: 92281405
	s_mul_hi_i32 s5, s6, s20                                   // 000000004620: 96851406
	s_mul_i32 s4, s6, s20                                      // 000000004624: 92041406
	s_mul_hi_i32 s43, s7, s20                                  // 000000004628: 96AB1407
	s_mul_i32 s42, s7, s20                                     // 00000000462C: 922A1407
	s_lshl_b64 s[6:7], s[2:3], 2                               // 000000004630: 8E868202
	s_lshl_b64 s[2:3], s[40:41], 2                             // 000000004634: 8E828228
	s_lshl_b64 s[4:5], s[4:5], 2                               // 000000004638: 8E848204
	s_lshl_b64 s[40:41], s[42:43], 2                           // 00000000463C: 8EA8822A
	v_mov_b32_e32 v7, s7                                       // 000000004640: 7E0E0207
	v_add_co_u32_e64 v26, s[6:7], s6, v4                       // 000000004644: D119061A 00020806
	v_mov_b32_e32 v10, s3                                      // 00000000464C: 7E140203
	v_add_co_u32_e32 v6, vcc, s2, v4                           // 000000004650: 320C0802
	v_mov_b32_e32 v11, s5                                      // 000000004654: 7E160205
	v_add_co_u32_e64 v22, s[2:3], s4, v4                       // 000000004658: D1190216 00020804
	v_mov_b32_e32 v12, s41                                     // 000000004660: 7E180229
	v_add_co_u32_e64 v24, s[4:5], s40, v4                      // 000000004664: D1190418 00020828
	v_addc_co_u32_e64 v27, s[6:7], v5, v7, s[6:7]              // 00000000466C: D11C061B 001A0F05
	v_addc_co_u32_e32 v7, vcc, v5, v10, vcc                    // 000000004674: 380E1505
	v_addc_co_u32_e64 v23, vcc, v5, v11, s[2:3]                // 000000004678: D11C6A17 000A1705
	v_addc_co_u32_e64 v25, vcc, v5, v12, s[4:5]                // 000000004680: D11C6A19 00121905
	global_load_dwordx4 v[10:13], v[26:27], off                // 000000004688: DC5C8000 0A7F001A
	global_load_dwordx4 v[14:17], v[6:7], off                  // 000000004690: DC5C8000 0E7F0006
	global_load_dwordx4 v[18:21], v[22:23], off                // 000000004698: DC5C8000 127F0016
	s_add_i32 s2, s29, s38                                     // 0000000046A0: 8102261D
	s_add_u32 s36, s36, 16                                     // 0000000046A4: 80249024
	s_addc_u32 s37, s37, 0                                     // 0000000046A8: 82258025
	s_add_u32 s34, s34, 16                                     // 0000000046AC: 80229022
	s_addc_u32 s35, s35, 0                                     // 0000000046B0: 82238023
	s_cmp_lt_i32 s2, 4                                         // 0000000046B4: BF048402
	s_waitcnt vmcnt(2)                                         // 0000000046B8: BF8C0F72
	v_fma_f32 v0, s8, v10, v0                                  // 0000000046BC: D1CB0000 04021408
	v_fma_f32 v1, s8, v11, v1                                  // 0000000046C4: D1CB0001 04061608
	v_fma_f32 v2, s8, v12, v2                                  // 0000000046CC: D1CB0002 040A1808
	v_fmac_f32_e32 v3, s8, v13                                 // 0000000046D4: 76061A08
	global_load_dwordx4 v[10:13], v[24:25], off                // 0000000046D8: DC5C8000 0A7F0018
	s_waitcnt vmcnt(2)                                         // 0000000046E0: BF8C0F72
	v_fmac_f32_e32 v0, s9, v14                                 // 0000000046E4: 76001C09
	v_fmac_f32_e32 v1, s9, v15                                 // 0000000046E8: 76021E09
	v_fmac_f32_e32 v2, s9, v16                                 // 0000000046EC: 76042009
	v_fmac_f32_e32 v3, s9, v17                                 // 0000000046F0: 76062209
	s_waitcnt vmcnt(1)                                         // 0000000046F4: BF8C0F71
	v_fmac_f32_e32 v0, s10, v18                                // 0000000046F8: 7600240A
	v_fmac_f32_e32 v1, s10, v19                                // 0000000046FC: 7602260A
	v_fmac_f32_e32 v2, s10, v20                                // 000000004700: 7604280A
	v_fmac_f32_e32 v3, s10, v21                                // 000000004704: 76062A0A
	s_waitcnt vmcnt(0)                                         // 000000004708: BF8C0F70
	v_fmac_f32_e32 v0, s11, v10                                // 00000000470C: 7600140B
	v_fmac_f32_e32 v1, s11, v11                                // 000000004710: 7602160B
	v_fmac_f32_e32 v2, s11, v12                                // 000000004714: 7604180B
	v_fmac_f32_e32 v3, s11, v13                                // 000000004718: 76061A0B
	s_cbranch_scc0 65458                                       // 00000000471C: BF84FFB2 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x7e8>
	s_sub_i32 s28, 0, s38                                      // 000000004720: 819C2680
	s_cmp_ge_i32 s28, s29                                      // 000000004724: BF031D1C
	s_cbranch_scc1 40                                          // 000000004728: BF850028 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x9cc>
	s_ashr_i32 s3, s28, 31                                     // 00000000472C: 90039F1C
	s_mov_b32 s2, s28                                          // 000000004730: BE82001C
	s_lshl_b64 s[4:5], s[2:3], 2                               // 000000004734: 8E848202
	v_lshlrev_b64 v[4:5], 2, v[8:9]                            // 000000004738: D28F0004 00021082
	s_add_u32 s2, s22, s4                                      // 000000004740: 80020416
	s_addc_u32 s3, s23, s5                                     // 000000004744: 82030517
	v_mov_b32_e32 v6, s25                                      // 000000004748: 7E0C0219
	v_add_co_u32_e32 v4, vcc, s24, v4                          // 00000000474C: 32080818
	s_add_u32 s4, s12, s4                                      // 000000004750: 8004040C
	v_addc_co_u32_e32 v5, vcc, v6, v5, vcc                     // 000000004754: 380A0B06
	s_addc_u32 s5, s13, s5                                     // 000000004758: 8205050D
	s_load_dword s6, s[4:5], 0x0                               // 00000000475C: C0020182 00000000
	s_add_i32 s28, s28, 1                                      // 000000004764: 811C811C
	s_waitcnt lgkmcnt(0)                                       // 000000004768: BF8CC07F
	s_mul_hi_i32 s7, s6, s20                                   // 00000000476C: 96871406
	s_mul_i32 s6, s6, s20                                      // 000000004770: 92061406
	s_lshl_b64 s[6:7], s[6:7], 2                               // 000000004774: 8E868206
	v_mov_b32_e32 v7, s7                                       // 000000004778: 7E0E0207
	v_add_co_u32_e32 v6, vcc, s6, v4                           // 00000000477C: 320C0806
	v_addc_co_u32_e32 v7, vcc, v5, v7, vcc                     // 000000004780: 380E0F05
	global_load_dwordx4 v[10:13], v[6:7], off                  // 000000004784: DC5C8000 0A7F0006
	s_load_dword s6, s[2:3], 0x0                               // 00000000478C: C0020181 00000000
	s_add_u32 s2, s2, 4                                        // 000000004794: 80028402
	s_addc_u32 s3, s3, 0                                       // 000000004798: 82038003
	s_add_u32 s4, s4, 4                                        // 00000000479C: 80048404
	s_addc_u32 s5, s5, 0                                       // 0000000047A0: 82058005
	s_cmp_lt_i32 s28, s29                                      // 0000000047A4: BF041D1C
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000047A8: BF8C0070
	v_fma_f32 v0, s6, v10, v0                                  // 0000000047AC: D1CB0000 04021406
	v_fma_f32 v1, s6, v11, v1                                  // 0000000047B4: D1CB0001 04061606
	v_fma_f32 v2, s6, v12, v2                                  // 0000000047BC: D1CB0002 040A1806
	v_fmac_f32_e32 v3, s6, v13                                 // 0000000047C4: 76061A06
	s_cbranch_scc1 65508                                       // 0000000047C8: BF85FFE4 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0x95c>
	s_mov_b32 s4, 0                                            // 0000000047CC: BE840080
	s_mov_b32 s5, s4                                           // 0000000047D0: BE850004
	s_mov_b32 s6, s4                                           // 0000000047D4: BE860004
	s_mov_b32 s7, s4                                           // 0000000047D8: BE870004
	s_cmp_lt_i32 s26, 4                                        // 0000000047DC: BF04841A
	s_cbranch_scc1 93                                          // 0000000047E0: BF85005D <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0xb58>
	v_lshlrev_b64 v[4:5], 2, v[8:9]                            // 0000000047E4: D28F0004 00021082
	v_mov_b32_e32 v6, s25                                      // 0000000047EC: 7E0C0219
	v_add_co_u32_e32 v10, vcc, s24, v4                         // 0000000047F0: 32140818
	v_addc_co_u32_e32 v11, vcc, v6, v5, vcc                    // 0000000047F4: 38160B06
	s_ashr_i32 s3, s27, 31                                     // 0000000047F8: 90039F1B
	s_mov_b32 s2, s27                                          // 0000000047FC: BE82001B
	v_mov_b32_e32 v4, s4                                       // 000000004800: 7E080204
	s_sub_i32 s28, 0, s27                                      // 000000004804: 819C1B80
	s_lshl_b64 s[8:9], s[2:3], 2                               // 000000004808: 8E888202
	v_mov_b32_e32 v5, s5                                       // 00000000480C: 7E0A0205
	v_mov_b32_e32 v6, s6                                       // 000000004810: 7E0C0206
	v_mov_b32_e32 v7, s7                                       // 000000004814: 7E0E0207
	s_mov_b64 s[10:11], s[12:13]                               // 000000004818: BE8A010C
	s_mov_b64 s[26:27], s[22:23]                               // 00000000481C: BE9A0116
	s_add_u32 s2, s26, s8                                      // 000000004820: 8002081A
	s_addc_u32 s3, s27, s9                                     // 000000004824: 8203091B
	s_load_dwordx4 s[4:7], s[2:3], 0x0                         // 000000004828: C00A0101 00000000
	s_add_u32 s2, s10, s8                                      // 000000004830: 8002080A
	s_addc_u32 s3, s11, s9                                     // 000000004834: 8203090B
	s_load_dwordx4 s[36:39], s[2:3], 0x0                       // 000000004838: C00A0901 00000000
	s_add_i32 s28, s28, -4                                     // 000000004840: 811CC41C
	s_waitcnt lgkmcnt(0)                                       // 000000004844: BF8CC07F
	s_mul_hi_i32 s3, s36, s20                                  // 000000004848: 96831424
	s_mul_i32 s2, s36, s20                                     // 00000000484C: 92021424
	s_lshl_b64 s[2:3], s[2:3], 2                               // 000000004850: 8E828202
	v_mov_b32_e32 v13, s3                                      // 000000004854: 7E1A0203
	v_add_co_u32_e64 v12, s[2:3], s2, v10                      // 000000004858: D119020C 00021402
	v_addc_co_u32_e64 v13, s[2:3], v11, v13, s[2:3]            // 000000004860: D11C020D 000A1B0B
	global_load_dwordx4 v[12:15], v[12:13], off                // 000000004868: DC5C8000 0C7F000C
	s_mul_hi_i32 s31, s37, s20                                 // 000000004870: 969F1425
	s_mul_i32 s30, s37, s20                                    // 000000004874: 921E1425
	s_lshl_b64 s[30:31], s[30:31], 2                           // 000000004878: 8E9E821E
	v_mov_b32_e32 v17, s31                                     // 00000000487C: 7E22021F
	v_add_co_u32_e32 v16, vcc, s30, v10                        // 000000004880: 3220141E
	v_addc_co_u32_e32 v17, vcc, v11, v17, vcc                  // 000000004884: 3822230B
	s_mul_hi_i32 s35, s38, s20                                 // 000000004888: 96A31426
	s_mul_i32 s34, s38, s20                                    // 00000000488C: 92221426
	s_mul_hi_i32 s37, s39, s20                                 // 000000004890: 96A51427
	s_mul_i32 s36, s39, s20                                    // 000000004894: 92241427
	s_lshl_b64 s[34:35], s[34:35], 2                           // 000000004898: 8EA28222
	s_lshl_b64 s[36:37], s[36:37], 2                           // 00000000489C: 8EA48224
	v_mov_b32_e32 v19, s35                                     // 0000000048A0: 7E260223
	v_add_co_u32_e64 v18, s[2:3], s34, v10                     // 0000000048A4: D1190212 00021422
	v_addc_co_u32_e64 v19, s[2:3], v11, v19, s[2:3]            // 0000000048AC: D11C0213 000A270B
	s_add_i32 s2, s21, s28                                     // 0000000048B4: 81021C15
	s_add_u32 s26, s26, 16                                     // 0000000048B8: 801A901A
	s_addc_u32 s27, s27, 0                                     // 0000000048BC: 821B801B
	s_add_u32 s10, s10, 16                                     // 0000000048C0: 800A900A
	s_addc_u32 s11, s11, 0                                     // 0000000048C4: 820B800B
	s_cmp_lt_i32 s2, 4                                         // 0000000048C8: BF048402
	s_waitcnt vmcnt(0)                                         // 0000000048CC: BF8C0F70
	v_fma_f32 v4, s4, v12, v4                                  // 0000000048D0: D1CB0004 04121804
	v_fma_f32 v5, s4, v13, v5                                  // 0000000048D8: D1CB0005 04161A04
	v_fma_f32 v6, s4, v14, v6                                  // 0000000048E0: D1CB0006 041A1C04
	v_fmac_f32_e32 v7, s4, v15                                 // 0000000048E8: 760E1E04
	global_load_dwordx4 v[12:15], v[16:17], off                // 0000000048EC: DC5C8000 0C7F0010
	v_add_co_u32_e32 v16, vcc, s36, v10                        // 0000000048F4: 32201424
	s_waitcnt vmcnt(0)                                         // 0000000048F8: BF8C0F70
	v_fmac_f32_e32 v4, s5, v12                                 // 0000000048FC: 76081805
	v_mov_b32_e32 v12, s37                                     // 000000004900: 7E180225
	v_fmac_f32_e32 v5, s5, v13                                 // 000000004904: 760A1A05
	v_fmac_f32_e32 v6, s5, v14                                 // 000000004908: 760C1C05
	v_fmac_f32_e32 v7, s5, v15                                 // 00000000490C: 760E1E05
	v_addc_co_u32_e32 v17, vcc, v11, v12, vcc                  // 000000004910: 3822190B
	global_load_dwordx4 v[12:15], v[18:19], off                // 000000004914: DC5C8000 0C7F0012
	s_waitcnt vmcnt(0)                                         // 00000000491C: BF8C0F70
	v_fmac_f32_e32 v4, s6, v12                                 // 000000004920: 76081806
	v_fmac_f32_e32 v5, s6, v13                                 // 000000004924: 760A1A06
	v_fmac_f32_e32 v6, s6, v14                                 // 000000004928: 760C1C06
	v_fmac_f32_e32 v7, s6, v15                                 // 00000000492C: 760E1E06
	global_load_dwordx4 v[12:15], v[16:17], off                // 000000004930: DC5C8000 0C7F0010
	s_waitcnt vmcnt(0)                                         // 000000004938: BF8C0F70
	v_fmac_f32_e32 v4, s7, v12                                 // 00000000493C: 76081807
	v_fmac_f32_e32 v5, s7, v13                                 // 000000004940: 760A1A07
	v_fmac_f32_e32 v6, s7, v14                                 // 000000004944: 760C1C07
	v_fmac_f32_e32 v7, s7, v15                                 // 000000004948: 760E1E07
	s_cbranch_scc0 65460                                       // 00000000494C: BF84FFB4 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0xa20>
	s_sub_i32 s27, 0, s28                                      // 000000004950: 819B1C80
	s_branch 4                                                 // 000000004954: BF820004 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0xb68>
	v_mov_b32_e32 v4, s4                                       // 000000004958: 7E080204
	v_mov_b32_e32 v5, s5                                       // 00000000495C: 7E0A0205
	v_mov_b32_e32 v6, s6                                       // 000000004960: 7E0C0206
	v_mov_b32_e32 v7, s7                                       // 000000004964: 7E0E0207
	s_cmp_ge_i32 s27, s21                                      // 000000004968: BF03151B
	s_cbranch_scc1 40                                          // 00000000496C: BF850028 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0xc10>
	s_ashr_i32 s3, s27, 31                                     // 000000004970: 90039F1B
	s_mov_b32 s2, s27                                          // 000000004974: BE82001B
	s_lshl_b64 s[4:5], s[2:3], 2                               // 000000004978: 8E848202
	v_lshlrev_b64 v[10:11], 2, v[8:9]                          // 00000000497C: D28F000A 00021082
	s_add_u32 s2, s22, s4                                      // 000000004984: 80020416
	s_addc_u32 s3, s23, s5                                     // 000000004988: 82030517
	v_mov_b32_e32 v12, s25                                     // 00000000498C: 7E180219
	v_add_co_u32_e32 v10, vcc, s24, v10                        // 000000004990: 32141418
	s_add_u32 s4, s12, s4                                      // 000000004994: 8004040C
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 000000004998: 3816170C
	s_addc_u32 s5, s13, s5                                     // 00000000499C: 8205050D
	s_load_dword s6, s[4:5], 0x0                               // 0000000049A0: C0020182 00000000
	s_add_i32 s27, s27, 1                                      // 0000000049A8: 811B811B
	s_waitcnt lgkmcnt(0)                                       // 0000000049AC: BF8CC07F
	s_mul_hi_i32 s7, s6, s20                                   // 0000000049B0: 96871406
	s_mul_i32 s6, s6, s20                                      // 0000000049B4: 92061406
	s_lshl_b64 s[6:7], s[6:7], 2                               // 0000000049B8: 8E868206
	v_mov_b32_e32 v13, s7                                      // 0000000049BC: 7E1A0207
	v_add_co_u32_e32 v12, vcc, s6, v10                         // 0000000049C0: 32181406
	v_addc_co_u32_e32 v13, vcc, v11, v13, vcc                  // 0000000049C4: 381A1B0B
	global_load_dwordx4 v[12:15], v[12:13], off                // 0000000049C8: DC5C8000 0C7F000C
	s_load_dword s6, s[2:3], 0x0                               // 0000000049D0: C0020181 00000000
	s_add_u32 s2, s2, 4                                        // 0000000049D8: 80028402
	s_addc_u32 s3, s3, 0                                       // 0000000049DC: 82038003
	s_add_u32 s4, s4, 4                                        // 0000000049E0: 80048404
	s_addc_u32 s5, s5, 0                                       // 0000000049E4: 82058005
	s_cmp_lt_i32 s27, s21                                      // 0000000049E8: BF04151B
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000049EC: BF8C0070
	v_fma_f32 v4, s6, v12, v4                                  // 0000000049F0: D1CB0004 04121806
	v_fma_f32 v5, s6, v13, v5                                  // 0000000049F8: D1CB0005 04161A06
	v_fma_f32 v6, s6, v14, v6                                  // 000000004A00: D1CB0006 041A1C06
	v_fmac_f32_e32 v7, s6, v15                                 // 000000004A08: 760E1E06
	s_cbranch_scc1 65508                                       // 000000004A0C: BF85FFE4 <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0xba0>
	s_mul_i32 s2, s16, s33                                     // 000000004A10: 92022110
	s_mul_hi_u32 s3, s16, s20                                  // 000000004A14: 96031410
	s_add_i32 s2, s3, s2                                       // 000000004A18: 81020203
	s_mul_i32 s3, s17, s20                                     // 000000004A1C: 92031411
	s_add_i32 s3, s2, s3                                       // 000000004A20: 81030302
	s_mul_i32 s2, s16, s20                                     // 000000004A24: 92021410
	s_lshl_b64 s[2:3], s[2:3], 2                               // 000000004A28: 8E828202
	s_add_u32 s2, s18, s2                                      // 000000004A2C: 80020212
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 000000004A30: D28F0008 00021082
	s_addc_u32 s3, s19, s3                                     // 000000004A38: 82030313
	v_mov_b32_e32 v11, s3                                      // 000000004A3C: 7E160203
	v_add_co_u32_e32 v10, vcc, s2, v8                          // 000000004A40: 32141002
	v_addc_co_u32_e32 v11, vcc, v11, v9, vcc                   // 000000004A44: 3816130B
	s_andn2_b64 vcc, exec, s[0:1]                              // 000000004A48: 89EA007E
	global_store_dwordx4 v[10:11], v[0:3], off                 // 000000004A4C: DC7C8000 007F000A
	s_cbranch_vccnz 14                                         // 000000004A54: BF87000E <_ZN14diag_variant_b12_GLOBAL__N_126csr_rowpair_register_mergeEiiPKiS2_PKfS4_Pf+0xc90>
	s_mul_i32 s0, s14, s33                                     // 000000004A58: 9200210E
	s_mul_hi_u32 s1, s14, s20                                  // 000000004A5C: 9601140E
	s_add_i32 s0, s1, s0                                       // 000000004A60: 81000001
	s_mul_i32 s1, s15, s20                                     // 000000004A64: 9201140F
	s_add_i32 s1, s0, s1                                       // 000000004A68: 81010100
	s_mul_i32 s0, s14, s20                                     // 000000004A6C: 9200140E
	s_lshl_b64 s[0:1], s[0:1], 2                               // 000000004A70: 8E808200
	s_add_u32 s0, s18, s0                                      // 000000004A74: 80000012
	s_addc_u32 s1, s19, s1                                     // 000000004A78: 82010113
	v_mov_b32_e32 v1, s1                                       // 000000004A7C: 7E020201
	v_add_co_u32_e32 v0, vcc, s0, v8                           // 000000004A80: 32001000
	v_addc_co_u32_e32 v1, vcc, v1, v9, vcc                     // 000000004A84: 38021301
	global_store_dwordx4 v[0:1], v[4:7], off                   // 000000004A88: DC7C8000 007F0400
	s_endpgm                                                   // 000000004A90: BF810000
		...

0000000000004b00 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf>:
	s_mov_b32 s9, 0                                            // 000000004B00: BE890080
	s_mov_b32 s8, s7                                           // 000000004B04: BE880007
	s_mov_b32 s7, s9                                           // 000000004B08: BE870009
	s_lshl_b64 s[34:35], s[6:7], 3                             // 000000004B0C: 8EA28306
	v_mov_b32_e32 v2, s35                                      // 000000004B10: 7E040223
	v_add_co_u32_e32 v4, vcc, s34, v1                          // 000000004B14: 32080222
	s_load_dwordx2 s[22:23], s[4:5], 0x0                       // 000000004B18: C0060582 00000000
	s_load_dwordx2 s[2:3], s[4:5], 0x8                         // 000000004B20: C0060082 00000008
	s_load_dwordx2 s[24:25], s[4:5], 0x10                      // 000000004B28: C0060602 00000010
	s_load_dwordx2 s[26:27], s[4:5], 0x18                      // 000000004B30: C0060682 00000018
	s_load_dwordx2 s[28:29], s[4:5], 0x20                      // 000000004B38: C0060702 00000020
	s_load_dwordx2 s[20:21], s[4:5], 0x28                      // 000000004B40: C0060502 00000028
	v_addc_co_u32_e32 v5, vcc, 0, v2, vcc                      // 000000004B48: 380A0480
	s_waitcnt lgkmcnt(0)                                       // 000000004B4C: BF8CC07F
	s_ashr_i32 s5, s22, 31                                     // 000000004B50: 90059F16
	s_mov_b32 s4, s22                                          // 000000004B54: BE840016
	v_cmp_gt_u64_e64 s[0:1], s[4:5], v[4:5]                    // 000000004B58: D0EC0000 00020804
	v_mov_b32_e32 v6, 0                                        // 000000004B60: 7E0C0280
	v_mov_b32_e32 v7, 0                                        // 000000004B64: 7E0E0280
	s_and_saveexec_b64 s[6:7], s[0:1]                          // 000000004B68: BE862000
	s_cbranch_execz 7                                          // 000000004B6C: BF880007 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x8c>
	v_lshlrev_b64 v[2:3], 2, v[4:5]                            // 000000004B70: D28F0002 00020882
	v_mov_b32_e32 v6, s3                                       // 000000004B78: 7E0C0203
	v_add_co_u32_e32 v2, vcc, s2, v2                           // 000000004B7C: 32040402
	v_addc_co_u32_e32 v3, vcc, v6, v3, vcc                     // 000000004B80: 38060706
	global_load_dwordx2 v[6:7], v[2:3], off                    // 000000004B84: DC548000 067F0002
	s_or_b64 exec, exec, s[6:7]                                // 000000004B8C: 87FE067E
	s_lshl_b64 s[6:7], s[8:9], 8                               // 000000004B90: 8E868808
	s_add_u32 s8, s34, 8                                       // 000000004B94: 80088822
	v_mov_b32_e32 v2, s4                                       // 000000004B98: 7E040204
	s_addc_u32 s9, s35, 0                                      // 000000004B9C: 82098023
	v_mov_b32_e32 v3, s5                                       // 000000004BA0: 7E060205
	v_cmp_lt_u64_e32 vcc, s[8:9], v[2:3]                       // 000000004BA4: 7DD20408
	v_or_b32_e32 v2, s6, v0                                    // 000000004BA8: 28040006
	s_and_b64 s[10:11], vcc, exec                              // 000000004BAC: 868A7E6A
	s_cselect_b32 s5, s9, s5                                   // 000000004BB0: 85050509
	s_cselect_b32 s4, s8, s4                                   // 000000004BB4: 85040408
	s_lshl_b64 s[4:5], s[4:5], 2                               // 000000004BB8: 8E848204
	s_add_u32 s4, s2, s4                                       // 000000004BBC: 80040402
	s_addc_u32 s5, s3, s5                                      // 000000004BC0: 82050503
	s_lshl_b64 s[8:9], s[34:35], 2                             // 000000004BC4: 8E888222
	s_add_u32 s36, s2, s8                                      // 000000004BC8: 80240802
	s_addc_u32 s37, s3, s9                                     // 000000004BCC: 82250903
	s_load_dword s2, s[4:5], 0x0                               // 000000004BD0: C0020082 00000000
	s_load_dword s3, s[36:37], 0x0                             // 000000004BD8: C00200D2 00000000
	v_mov_b32_e32 v3, s7                                       // 000000004BE0: 7E060207
	s_waitcnt lgkmcnt(0)                                       // 000000004BE4: BF8CC07F
	s_sub_i32 s2, s2, s3                                       // 000000004BE8: 81820302
	s_cmpk_gt_i32 s2, 0x3ff                                    // 000000004BEC: B20203FF
	s_cbranch_scc0 374                                         // 000000004BF0: BF840176 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x6cc>
	v_cmp_eq_u32_e32 vcc, 0, v0                                // 000000004BF4: 7D940080
	s_and_saveexec_b64 s[2:3], vcc                             // 000000004BF8: BE82206A
	s_cbranch_execz 5                                          // 000000004BFC: BF880005 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x114>
	s_waitcnt vmcnt(0)                                         // 000000004C00: BF8C0F70
	v_sub_u32_e32 v8, v7, v6                                   // 000000004C04: 6A100D07
	v_lshlrev_b32_e32 v9, 2, v1                                // 000000004C08: 24120282
	ds_write_b32 v9, v8 offset:18432                           // 000000004C0C: D81A4800 00000809
	s_or_b64 exec, exec, s[2:3]                                // 000000004C14: 87FE027E
	s_movk_i32 s2, 0x4800                                      // 000000004C18: B0024800
	v_add_u32_e64 v8, s2, 0                                    // 000000004C1C: D1340008 00010002
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000004C24: BF8C0070
	s_barrier                                                  // 000000004C28: BF8A0000
	s_waitcnt lgkmcnt(0)                                       // 000000004C2C: BF8CC07F
	ds_read2_b64 v[10:13], v8 offset1:1                        // 000000004C30: D8EE0100 0A000008
	ds_read2_b64 v[14:17], v8 offset0:2 offset1:3              // 000000004C38: D8EE0302 0E000008
	v_mov_b32_e32 v9, 0                                        // 000000004C40: 7E120280
	s_waitcnt lgkmcnt(1)                                       // 000000004C44: BF8CC17F
	v_readfirstlane_b32 s4, v10                                // 000000004C48: 7E08050A
	v_readfirstlane_b32 s2, v11                                // 000000004C4C: 7E04050B
	s_max_i32 s5, s2, 0                                        // 000000004C50: 84058002
	s_max_i32 s6, s2, s4                                       // 000000004C54: 84060402
	s_cmp_gt_i32 s2, s4                                        // 000000004C58: BF020402
	s_cselect_b64 s[18:19], -1, 0                              // 000000004C5C: 859280C1
	s_and_b64 s[2:3], s[18:19], exec                           // 000000004C60: 86827E12
	s_cselect_b32 s2, s4, s5                                   // 000000004C64: 85020504
	v_readfirstlane_b32 s3, v12                                // 000000004C68: 7E06050C
	s_max_i32 s8, s3, s2                                       // 000000004C6C: 84080203
	s_max_i32 s9, s3, s6                                       // 000000004C70: 84090603
	s_cmp_gt_i32 s3, s6                                        // 000000004C74: BF020603
	s_cselect_b64 s[38:39], -1, 0                              // 000000004C78: 85A680C1
	s_and_b64 s[2:3], s[38:39], exec                           // 000000004C7C: 86827E26
	v_readfirstlane_b32 s7, v13                                // 000000004C80: 7E0E050D
	s_cselect_b32 s2, s6, s8                                   // 000000004C84: 85020806
	s_max_i32 s6, s7, s2                                       // 000000004C88: 84060207
	s_max_i32 s8, s7, s9                                       // 000000004C8C: 84080907
	s_cmp_gt_i32 s7, s9                                        // 000000004C90: BF020907
	s_cselect_b64 s[40:41], -1, 0                              // 000000004C94: 85A880C1
	s_and_b64 s[2:3], s[40:41], exec                           // 000000004C98: 86827E28
	s_waitcnt lgkmcnt(0)                                       // 000000004C9C: BF8CC07F
	v_readfirstlane_b32 s5, v14                                // 000000004CA0: 7E0A050E
	s_cselect_b32 s2, s9, s6                                   // 000000004CA4: 85020609
	s_max_i32 s6, s5, s2                                       // 000000004CA8: 84060205
	s_max_i32 s7, s5, s8                                       // 000000004CAC: 84070805
	s_cmp_gt_i32 s5, s8                                        // 000000004CB0: BF020805
	s_cselect_b64 s[42:43], -1, 0                              // 000000004CB4: 85AA80C1
	s_and_b64 s[2:3], s[42:43], exec                           // 000000004CB8: 86827E2A
	v_readfirstlane_b32 s4, v15                                // 000000004CBC: 7E08050F
	s_cselect_b32 s2, s8, s6                                   // 000000004CC0: 85020608
	s_max_i32 s5, s4, s2                                       // 000000004CC4: 84050204
	s_max_i32 s6, s4, s7                                       // 000000004CC8: 84060704
	s_cmp_gt_i32 s4, s7                                        // 000000004CCC: BF020704
	s_cselect_b64 s[44:45], -1, 0                              // 000000004CD0: 85AC80C1
	s_and_b64 s[2:3], s[44:45], exec                           // 000000004CD4: 86827E2C
	s_cselect_b32 s2, s7, s5                                   // 000000004CD8: 85020507
	v_readfirstlane_b32 s3, v16                                // 000000004CDC: 7E060510
	s_max_i32 s5, s3, s2                                       // 000000004CE0: 84050203
	s_max_i32 s7, s3, s6                                       // 000000004CE4: 84070603
	s_cmp_gt_i32 s3, s6                                        // 000000004CE8: BF020603
	s_cselect_b64 s[46:47], -1, 0                              // 000000004CEC: 85AE80C1
	s_and_b64 s[2:3], s[46:47], exec                           // 000000004CF0: 86827E2E
	v_readfirstlane_b32 s4, v17                                // 000000004CF4: 7E080511
	s_cselect_b32 s2, s6, s5                                   // 000000004CF8: 85020506
	s_max_i32 s5, s4, s2                                       // 000000004CFC: 84050204
	s_max_i32 s22, s4, s7                                      // 000000004D00: 84160704
	s_cmp_gt_i32 s4, s7                                        // 000000004D04: BF020704
	s_cselect_b64 s[48:49], -1, 0                              // 000000004D08: 85B080C1
	s_and_b64 s[2:3], s[48:49], exec                           // 000000004D0C: 86827E30
	s_cselect_b32 s2, s7, s5                                   // 000000004D10: 85020507
	s_cmpk_gt_i32 s22, 0x3ff                                   // 000000004D14: B21603FF
	s_cselect_b64 s[4:5], -1, 0                                // 000000004D18: 858480C1
	s_ashr_i32 s3, s2, 31                                      // 000000004D1C: 90039F02
	v_mov_b32_e32 v8, s22                                      // 000000004D20: 7E100216
	s_lshl_b64 s[2:3], s[2:3], 2                               // 000000004D24: 8E828202
	v_cmp_le_i64_e32 vcc, s[2:3], v[8:9]                       // 000000004D28: 7DC61002
	s_and_b64 s[2:3], s[4:5], vcc                              // 000000004D2C: 86826A04
	s_and_b64 vcc, exec, s[2:3]                                // 000000004D30: 86EA027E
	s_cbranch_vccnz 296                                        // 000000004D34: BF870128 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x6d8>
	v_cmp_gt_i32_e32 vcc, v7, v6                               // 000000004D38: 7D880D07
	v_mov_b32_e32 v8, 0                                        // 000000004D3C: 7E100280
	v_mov_b32_e32 v14, 0                                       // 000000004D40: 7E1C0280
	v_mov_b32_e32 v15, 0                                       // 000000004D44: 7E1E0280
	v_mov_b32_e32 v16, 0                                       // 000000004D48: 7E200280
	v_mov_b32_e32 v17, 0                                       // 000000004D4C: 7E220280
	v_mov_b32_e32 v18, 0                                       // 000000004D50: 7E240280
	v_mov_b32_e32 v19, 0                                       // 000000004D54: 7E260280
	s_and_saveexec_b64 s[30:31], vcc                           // 000000004D58: BE9E206A
	s_cbranch_execz 290                                        // 000000004D5C: BF880122 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x6e8>
	v_add_co_u32_e32 v8, vcc, 32, v2                           // 000000004D60: 321004A0
	s_ashr_i32 s51, s23, 31                                    // 000000004D64: 90339F17
	s_mov_b32 s50, s23                                         // 000000004D68: BEB20017
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000004D6C: 38120680
	v_cmp_gt_u64_e64 s[4:5], s[50:51], v[8:9]                  // 000000004D70: D0EC0004 00021032
	v_add_co_u32_e32 v8, vcc, 64, v2                           // 000000004D78: 321004C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000004D7C: 38120680
	v_cmp_gt_u64_e64 s[6:7], s[50:51], v[8:9]                  // 000000004D80: D0EC0006 00021032
	v_add_co_u32_e32 v8, vcc, 0x60, v2                         // 000000004D88: 321004FF 00000060
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000004D90: 38120680
	v_cmp_gt_u64_e64 s[8:9], s[50:51], v[8:9]                  // 000000004D94: D0EC0008 00021032
	v_add_co_u32_e32 v8, vcc, 0x80, v2                         // 000000004D9C: 321004FF 00000080
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000004DA4: 38120680
	v_cmp_gt_u64_e64 s[10:11], s[50:51], v[8:9]                // 000000004DA8: D0EC000A 00021032
	v_add_co_u32_e32 v8, vcc, 0xa0, v2                         // 000000004DB0: 321004FF 000000A0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000004DB8: 38120680
	v_cmp_gt_u64_e64 s[12:13], s[50:51], v[8:9]                // 000000004DBC: D0EC000C 00021032
	v_add_co_u32_e32 v8, vcc, 0xc0, v2                         // 000000004DC4: 321004FF 000000C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000004DCC: 38120680
	v_cmp_gt_u64_e64 s[14:15], s[50:51], v[8:9]                // 000000004DD0: D0EC000E 00021032
	v_add_co_u32_e32 v8, vcc, 0xe0, v2                         // 000000004DD8: 321004FF 000000E0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000004DE0: 38120680
	v_cmp_gt_u64_e64 s[2:3], s[50:51], v[2:3]                  // 000000004DE4: D0EC0002 00020432
	v_cmp_gt_u64_e32 vcc, s[50:51], v[8:9]                     // 000000004DEC: 7DD81032
	s_mov_b64 s[52:53], 0                                      // 000000004DF0: BEB40180
	v_mov_b32_e32 v19, 0                                       // 000000004DF4: 7E260280
	v_mov_b32_e32 v18, 0                                       // 000000004DF8: 7E240280
	v_mov_b32_e32 v17, 0                                       // 000000004DFC: 7E220280
	v_mov_b32_e32 v16, 0                                       // 000000004E00: 7E200280
	v_mov_b32_e32 v15, 0                                       // 000000004E04: 7E1E0280
	v_mov_b32_e32 v14, 0                                       // 000000004E08: 7E1C0280
	v_mov_b32_e32 v8, 0                                        // 000000004E0C: 7E100280
	v_mov_b32_e32 v9, 0                                        // 000000004E10: 7E120280
	v_mov_b32_e32 v12, v6                                      // 000000004E14: 7E180306
	s_branch 8                                                 // 000000004E18: BF820008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x33c>
	s_or_b64 exec, exec, s[56:57]                              // 000000004E1C: 87FE387E
	s_or_b64 exec, exec, s[54:55]                              // 000000004E20: 87FE367E
	v_add_u32_e32 v12, v13, v12                                // 000000004E24: 6818190D
	v_cmp_ge_i32_e64 s[16:17], v12, v7                         // 000000004E28: D0C60010 00020F0C
	s_or_b64 s[52:53], s[16:17], s[52:53]                      // 000000004E30: 87B43410
	s_andn2_b64 exec, exec, s[52:53]                           // 000000004E34: 89FE347E
	s_cbranch_execz 234                                        // 000000004E38: BF8800EA <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x6e4>
	v_sub_u32_e32 v10, v7, v12                                 // 000000004E3C: 6A141907
	v_min_i32_e32 v13, 32, v10                                 // 000000004E40: 181A14A0
	v_cmp_lt_i32_e64 s[16:17], v0, v13                         // 000000004E44: D0C10010 00021B00
	s_waitcnt vmcnt(1)                                         // 000000004E4C: BF8C0F71
	v_mov_b32_e32 v20, 0                                       // 000000004E50: 7E280280
	s_waitcnt vmcnt(0)                                         // 000000004E54: BF8C0F70
	v_mov_b32_e32 v21, 0                                       // 000000004E58: 7E2A0280
	s_and_saveexec_b64 s[54:55], s[16:17]                      // 000000004E5C: BEB62010
	s_cbranch_execz 20                                         // 000000004E60: BF880014 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x3b4>
	v_add_u32_e32 v20, v12, v0                                 // 000000004E64: 6828010C
	v_ashrrev_i32_e32 v21, 31, v20                             // 000000004E68: 222A289F
	v_lshlrev_b64 v[21:22], 2, v[20:21]                        // 000000004E6C: D28F0015 00022882
	v_mov_b32_e32 v11, s25                                     // 000000004E74: 7E160219
	v_add_co_u32_e64 v23, s[16:17], s24, v21                   // 000000004E78: D1191017 00022A18
	s_waitcnt lgkmcnt(0)                                       // 000000004E80: BF8CC07F
	v_addc_co_u32_e64 v24, s[16:17], v11, v22, s[16:17]        // 000000004E84: D11C1018 00422D0B
	v_mov_b32_e32 v11, s27                                     // 000000004E8C: 7E16021B
	v_add_co_u32_e64 v21, s[16:17], s26, v21                   // 000000004E90: D1191015 00022A1A
	v_addc_co_u32_e64 v22, s[16:17], v11, v22, s[16:17]        // 000000004E98: D11C1016 00422D0B
	global_load_dword v20, v[23:24], off                       // 000000004EA0: DC508000 147F0017
	s_nop 0                                                    // 000000004EA8: BF800000
	global_load_dword v21, v[21:22], off                       // 000000004EAC: DC508000 157F0015
	s_or_b64 exec, exec, s[54:55]                              // 000000004EB4: 87FE367E
	v_cmp_lt_i32_e64 s[16:17], 0, v10                          // 000000004EB8: D0C10010 00021480
	s_and_saveexec_b64 s[54:55], s[16:17]                      // 000000004EC0: BEB62010
	s_cbranch_execz 65494                                      // 000000004EC4: BF88FFD6 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x320>
	v_mbcnt_lo_u32_b32 v10, -1, 0                              // 000000004EC8: D28C000A 000100C1
	v_mbcnt_hi_u32_b32 v10, -1, v10                            // 000000004ED0: D28D000A 000214C1
	s_mov_b32 s33, 0                                           // 000000004ED8: BEA10080
	v_and_b32_e32 v22, 32, v10                                 // 000000004EDC: 262C14A0
	v_max_i32_e32 v23, 1, v13                                  // 000000004EE0: 1A2E1A81
	s_mov_b64 s[56:57], 0                                      // 000000004EE4: BEB80180
	s_branch 7                                                 // 000000004EE8: BF820007 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x408>
	s_or_b64 exec, exec, s[58:59]                              // 000000004EEC: 87FE3A7E
	s_add_i32 s33, s33, 1                                      // 000000004EF0: 81218121
	v_cmp_eq_u32_e64 s[16:17], s33, v23                        // 000000004EF4: D0CA0010 00022E21
	s_or_b64 s[56:57], s[16:17], s[56:57]                      // 000000004EFC: 87B83810
	s_andn2_b64 exec, exec, s[56:57]                           // 000000004F00: 89FE387E
	s_cbranch_execz 65477                                      // 000000004F04: BF88FFC5 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x31c>
	v_or_b32_e32 v10, s33, v22                                 // 000000004F08: 28142C21
	v_lshlrev_b32_e32 v10, 2, v10                              // 000000004F0C: 24141482
	s_waitcnt vmcnt(1)                                         // 000000004F10: BF8C0F71
	ds_bpermute_b32 v11, v10, v20                              // 000000004F14: D87E0000 0B00140A
	s_waitcnt vmcnt(0) lgkmcnt(1)                              // 000000004F1C: BF8C0170
	ds_bpermute_b32 v24, v10, v21                              // 000000004F20: D87E0000 1800150A
	s_waitcnt lgkmcnt(1)                                       // 000000004F28: BF8CC17F
	v_mad_i64_i32 v[10:11], s[16:17], v11, s50, 0              // 000000004F2C: D1E9100A 0200650B
	s_and_saveexec_b64 s[58:59], s[2:3]                        // 000000004F34: BEBA2002
	s_cbranch_execnz 22                                        // 000000004F38: BF890016 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x494>
	s_or_b64 exec, exec, s[58:59]                              // 000000004F3C: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[4:5]                        // 000000004F40: BEBA2004
	s_cbranch_execnz 37                                        // 000000004F44: BF890025 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x4dc>
	s_or_b64 exec, exec, s[58:59]                              // 000000004F48: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[6:7]                        // 000000004F4C: BEBA2006
	s_cbranch_execnz 52                                        // 000000004F50: BF890034 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x524>
	s_or_b64 exec, exec, s[58:59]                              // 000000004F54: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[8:9]                        // 000000004F58: BEBA2008
	s_cbranch_execnz 67                                        // 000000004F5C: BF890043 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x56c>
	s_or_b64 exec, exec, s[58:59]                              // 000000004F60: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[10:11]                      // 000000004F64: BEBA200A
	s_cbranch_execnz 82                                        // 000000004F68: BF890052 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x5b4>
	s_or_b64 exec, exec, s[58:59]                              // 000000004F6C: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[12:13]                      // 000000004F70: BEBA200C
	s_cbranch_execnz 97                                        // 000000004F74: BF890061 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x5fc>
	s_or_b64 exec, exec, s[58:59]                              // 000000004F78: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[14:15]                      // 000000004F7C: BEBA200E
	s_cbranch_execnz 112                                       // 000000004F80: BF890070 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x644>
	s_or_b64 exec, exec, s[58:59]                              // 000000004F84: 87FE3A7E
	s_and_saveexec_b64 s[58:59], vcc                           // 000000004F88: BEBA206A
	s_cbranch_execz 65495                                      // 000000004F8C: BF88FFD7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x3ec>
	s_branch 126                                               // 000000004F90: BF82007E <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x68c>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 000000004F94: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 000000004F9C: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000004FA4: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000004FAC: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 000000004FB0: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 000000004FB8: D11C101A 0042351B
	global_load_dword v25, v[25:26], off                       // 000000004FC0: DC508000 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000004FC8: BF8C0070
	v_fmac_f32_e32 v19, v25, v24                               // 000000004FCC: 76263119
	s_or_b64 exec, exec, s[58:59]                              // 000000004FD0: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[4:5]                        // 000000004FD4: BEBA2004
	s_cbranch_execz 65499                                      // 000000004FD8: BF88FFDB <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x448>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 000000004FDC: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 000000004FE4: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000004FEC: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000004FF4: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 000000004FF8: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 000000005000: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:128            // 000000005008: DC508080 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005010: BF8C0070
	v_fmac_f32_e32 v18, v25, v24                               // 000000005014: 76243119
	s_or_b64 exec, exec, s[58:59]                              // 000000005018: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[6:7]                        // 00000000501C: BEBA2006
	s_cbranch_execz 65484                                      // 000000005020: BF88FFCC <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x454>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 000000005024: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 00000000502C: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000005034: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 00000000503C: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 000000005040: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 000000005048: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:256            // 000000005050: DC508100 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005058: BF8C0070
	v_fmac_f32_e32 v17, v25, v24                               // 00000000505C: 76223119
	s_or_b64 exec, exec, s[58:59]                              // 000000005060: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[8:9]                        // 000000005064: BEBA2008
	s_cbranch_execz 65469                                      // 000000005068: BF88FFBD <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x460>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 00000000506C: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 000000005074: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 00000000507C: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000005084: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 000000005088: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 000000005090: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:384            // 000000005098: DC508180 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000050A0: BF8C0070
	v_fmac_f32_e32 v16, v25, v24                               // 0000000050A4: 76203119
	s_or_b64 exec, exec, s[58:59]                              // 0000000050A8: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[10:11]                      // 0000000050AC: BEBA200A
	s_cbranch_execz 65454                                      // 0000000050B0: BF88FFAE <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x46c>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 0000000050B4: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 0000000050BC: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 0000000050C4: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 0000000050CC: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 0000000050D0: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 0000000050D8: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:512            // 0000000050E0: DC508200 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000050E8: BF8C0070
	v_fmac_f32_e32 v15, v25, v24                               // 0000000050EC: 761E3119
	s_or_b64 exec, exec, s[58:59]                              // 0000000050F0: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[12:13]                      // 0000000050F4: BEBA200C
	s_cbranch_execz 65439                                      // 0000000050F8: BF88FF9F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x478>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 0000000050FC: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 000000005104: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 00000000510C: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000005114: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 000000005118: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 000000005120: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:640            // 000000005128: DC508280 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005130: BF8C0070
	v_fmac_f32_e32 v14, v25, v24                               // 000000005134: 761C3119
	s_or_b64 exec, exec, s[58:59]                              // 000000005138: 87FE3A7E
	s_and_saveexec_b64 s[58:59], s[14:15]                      // 00000000513C: BEBA200E
	s_cbranch_execz 65424                                      // 000000005140: BF88FF90 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x484>
	v_add_co_u32_e64 v25, s[16:17], v10, v2                    // 000000005144: D1191019 0002050A
	v_addc_co_u32_e64 v26, s[16:17], v11, v3, s[16:17]         // 00000000514C: D11C101A 0042070B
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000005154: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 00000000515C: 7E36021D
	v_add_co_u32_e64 v25, s[16:17], s28, v25                   // 000000005160: D1191019 0002321C
	v_addc_co_u32_e64 v26, s[16:17], v27, v26, s[16:17]        // 000000005168: D11C101A 0042351B
	global_load_dword v25, v[25:26], off offset:768            // 000000005170: DC508300 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005178: BF8C0070
	v_fmac_f32_e32 v8, v25, v24                                // 00000000517C: 76103119
	s_or_b64 exec, exec, s[58:59]                              // 000000005180: 87FE3A7E
	s_and_saveexec_b64 s[58:59], vcc                           // 000000005184: BEBA206A
	s_cbranch_execz 65368                                      // 000000005188: BF88FF58 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x3ec>
	v_add_co_u32_e64 v10, s[16:17], v10, v2                    // 00000000518C: D119100A 0002050A
	v_addc_co_u32_e64 v11, s[16:17], v11, v3, s[16:17]         // 000000005194: D11C100B 0042070B
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 00000000519C: D28F000A 00021482
	v_mov_b32_e32 v25, s29                                     // 0000000051A4: 7E32021D
	v_add_co_u32_e64 v10, s[16:17], s28, v10                   // 0000000051A8: D119100A 0002141C
	v_addc_co_u32_e64 v11, s[16:17], v25, v11, s[16:17]        // 0000000051B0: D11C100B 00421719
	global_load_dword v10, v[10:11], off offset:896            // 0000000051B8: DC508380 0A7F000A
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000051C0: BF8C0070
	v_fmac_f32_e32 v9, v10, v24                                // 0000000051C4: 7612310A
	s_branch 65352                                             // 0000000051C8: BF82FF48 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x3ec>
	s_mov_b64 s[30:31], 0                                      // 0000000051CC: BE9E0180
	s_cbranch_execnz 1906                                      // 0000000051D0: BF890772 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x249c>
	s_branch 2335                                              // 0000000051D4: BF82091F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b54>
	s_mov_b64 s[30:31], 0                                      // 0000000051D8: BE9E0180
	s_cbranch_execnz 139                                       // 0000000051DC: BF89008B <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x90c>
	s_branch 1901                                              // 0000000051E0: BF82076D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2498>
	s_or_b64 exec, exec, s[52:53]                              // 0000000051E4: 87FE347E
	s_or_b64 exec, exec, s[30:31]                              // 0000000051E8: 87FE1E7E
	s_mov_b64 s[2:3], 0                                        // 0000000051EC: BE820180
	s_mov_b64 s[30:31], 0                                      // 0000000051F0: BE9E0180
	s_and_saveexec_b64 s[4:5], s[0:1]                          // 0000000051F4: BE842000
	s_cbranch_execz 129                                        // 0000000051F8: BF880081 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x900>
	s_ashr_i32 s7, s23, 31                                     // 0000000051FC: 90079F17
	v_mul_lo_u32 v12, v5, s23                                  // 000000005200: D285000C 00002F05
	v_mul_lo_u32 v13, v4, s7                                   // 000000005208: D285000D 00000F04
	v_mad_u64_u32 v[10:11], s[8:9], v4, s23, 0                 // 000000005210: D1E8080A 02002F04
	s_mov_b32 s6, s23                                          // 000000005218: BE860017
	v_cmp_gt_u64_e32 vcc, s[6:7], v[2:3]                       // 00000000521C: 7DD80406
	v_add3_u32 v11, v11, v13, v12                              // 000000005220: D1FF000B 04321B0B
	s_and_saveexec_b64 s[8:9], vcc                             // 000000005228: BE88206A
	s_cbranch_execz 10                                         // 00000000522C: BF88000A <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x758>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 000000005230: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 000000005234: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000005238: D28F000C 00021882
	s_waitcnt vmcnt(1)                                         // 000000005240: BF8C0F71
	v_mov_b32_e32 v20, s21                                     // 000000005244: 7E280215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000005248: 32181814
	v_addc_co_u32_e32 v13, vcc, v20, v13, vcc                  // 00000000524C: 381A1B14
	global_store_dword v[12:13], v19, off                      // 000000005250: DC708000 007F130C
	s_or_b64 exec, exec, s[8:9]                                // 000000005258: 87FE087E
	v_add_co_u32_e32 v12, vcc, 32, v2                          // 00000000525C: 321804A0
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 000000005260: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 000000005264: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 000000005268: BE88206A
	s_cbranch_execz 9                                          // 00000000526C: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x794>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 000000005270: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 000000005274: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000005278: D28F000C 00021882
	v_mov_b32_e32 v19, s21                                     // 000000005280: 7E260215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000005284: 32181814
	v_addc_co_u32_e32 v13, vcc, v19, v13, vcc                  // 000000005288: 381A1B13
	global_store_dword v[12:13], v18, off offset:128           // 00000000528C: DC708080 007F120C
	s_or_b64 exec, exec, s[8:9]                                // 000000005294: 87FE087E
	v_add_co_u32_e32 v12, vcc, 64, v2                          // 000000005298: 321804C0
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 00000000529C: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 0000000052A0: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 0000000052A4: BE88206A
	s_cbranch_execz 9                                          // 0000000052A8: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x7d0>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 0000000052AC: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 0000000052B0: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 0000000052B4: D28F000C 00021882
	v_mov_b32_e32 v18, s21                                     // 0000000052BC: 7E240215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 0000000052C0: 32181814
	v_addc_co_u32_e32 v13, vcc, v18, v13, vcc                  // 0000000052C4: 381A1B12
	global_store_dword v[12:13], v17, off offset:256           // 0000000052C8: DC708100 007F110C
	s_or_b64 exec, exec, s[8:9]                                // 0000000052D0: 87FE087E
	v_add_co_u32_e32 v12, vcc, 0x60, v2                        // 0000000052D4: 321804FF 00000060
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 0000000052DC: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 0000000052E0: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 0000000052E4: BE88206A
	s_cbranch_execz 9                                          // 0000000052E8: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x810>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 0000000052EC: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 0000000052F0: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 0000000052F4: D28F000C 00021882
	v_mov_b32_e32 v17, s21                                     // 0000000052FC: 7E220215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000005300: 32181814
	v_addc_co_u32_e32 v13, vcc, v17, v13, vcc                  // 000000005304: 381A1B11
	global_store_dword v[12:13], v16, off offset:384           // 000000005308: DC708180 007F100C
	s_or_b64 exec, exec, s[8:9]                                // 000000005310: 87FE087E
	v_add_co_u32_e32 v12, vcc, 0x80, v2                        // 000000005314: 321804FF 00000080
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 00000000531C: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 000000005320: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 000000005324: BE88206A
	s_cbranch_execz 9                                          // 000000005328: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x850>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 00000000532C: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 000000005330: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000005334: D28F000C 00021882
	v_mov_b32_e32 v16, s21                                     // 00000000533C: 7E200215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000005340: 32181814
	v_addc_co_u32_e32 v13, vcc, v16, v13, vcc                  // 000000005344: 381A1B10
	global_store_dword v[12:13], v15, off offset:512           // 000000005348: DC708200 007F0F0C
	s_or_b64 exec, exec, s[8:9]                                // 000000005350: 87FE087E
	v_add_co_u32_e32 v12, vcc, 0xa0, v2                        // 000000005354: 321804FF 000000A0
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 00000000535C: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 000000005360: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 000000005364: BE88206A
	s_cbranch_execz 9                                          // 000000005368: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x890>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 00000000536C: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 000000005370: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000005374: D28F000C 00021882
	v_mov_b32_e32 v15, s21                                     // 00000000537C: 7E1E0215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000005380: 32181814
	v_addc_co_u32_e32 v13, vcc, v15, v13, vcc                  // 000000005384: 381A1B0F
	global_store_dword v[12:13], v14, off offset:640           // 000000005388: DC708280 007F0E0C
	s_or_b64 exec, exec, s[8:9]                                // 000000005390: 87FE087E
	v_add_co_u32_e32 v12, vcc, 0xc0, v2                        // 000000005394: 321804FF 000000C0
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 00000000539C: 381A0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[12:13]                     // 0000000053A0: 7DD81806
	s_and_saveexec_b64 s[8:9], vcc                             // 0000000053A4: BE88206A
	s_cbranch_execz 9                                          // 0000000053A8: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x8d0>
	v_add_co_u32_e32 v12, vcc, v10, v2                         // 0000000053AC: 3218050A
	v_addc_co_u32_e32 v13, vcc, v11, v3, vcc                   // 0000000053B0: 381A070B
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 0000000053B4: D28F000C 00021882
	v_mov_b32_e32 v14, s21                                     // 0000000053BC: 7E1C0215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 0000000053C0: 32181814
	v_addc_co_u32_e32 v13, vcc, v14, v13, vcc                  // 0000000053C4: 381A1B0E
	global_store_dword v[12:13], v8, off offset:768            // 0000000053C8: DC708300 007F080C
	s_or_b64 exec, exec, s[8:9]                                // 0000000053D0: 87FE087E
	v_add_co_u32_e32 v14, vcc, 0xe0, v2                        // 0000000053D4: 321C04FF 000000E0
	v_addc_co_u32_e32 v15, vcc, 0, v3, vcc                     // 0000000053DC: 381E0680
	v_cmp_gt_u64_e32 vcc, s[6:7], v[14:15]                     // 0000000053E0: 7DD81C06
	s_mov_b64 s[6:7], 0                                        // 0000000053E4: BE860180
	s_and_saveexec_b64 s[8:9], vcc                             // 0000000053E8: BE88206A
	v_add_co_u32_e32 v12, vcc, v10, v14                        // 0000000053EC: 32181D0A
	s_mov_b64 s[6:7], exec                                     // 0000000053F0: BE86017E
	v_addc_co_u32_e32 v13, vcc, v11, v15, vcc                  // 0000000053F4: 381A1F0B
	s_or_b64 exec, exec, s[8:9]                                // 0000000053F8: 87FE087E
	s_and_b64 s[30:31], s[6:7], exec                           // 0000000053FC: 869E7E06
	s_or_b64 exec, exec, s[4:5]                                // 000000005400: 87FE047E
	s_and_b64 vcc, exec, s[2:3]                                // 000000005404: 86EA027E
	s_cbranch_vccz 1763                                        // 000000005408: BF8606E3 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2498>
	v_cndmask_b32_e64 v8, 0, 1, s[18:19]                       // 00000000540C: D1000008 00490280
	s_and_b64 s[2:3], s[38:39], exec                           // 000000005414: 86827E26
	v_readfirstlane_b32 s2, v8                                 // 000000005418: 7E040508
	s_cselect_b32 s4, 2, s2                                    // 00000000541C: 85040282
	s_and_b64 s[2:3], s[40:41], exec                           // 000000005420: 86827E28
	s_cselect_b32 s4, 3, s4                                    // 000000005424: 85040483
	s_and_b64 s[2:3], s[42:43], exec                           // 000000005428: 86827E2A
	s_cselect_b32 s4, 4, s4                                    // 00000000542C: 85040484
	s_and_b64 s[2:3], s[44:45], exec                           // 000000005430: 86827E2C
	s_cselect_b32 s4, 5, s4                                    // 000000005434: 85040485
	s_and_b64 s[2:3], s[46:47], exec                           // 000000005438: 86827E2E
	s_cselect_b32 s4, 6, s4                                    // 00000000543C: 85040486
	s_and_b64 s[2:3], s[48:49], exec                           // 000000005440: 86827E30
	s_cselect_b32 s38, 7, s4                                   // 000000005444: 85260487
	v_cmp_eq_u32_e64 s[2:3], s38, v1                           // 000000005448: D0CA0002 00020226
	v_cmp_ne_u32_e32 vcc, s38, v1                              // 000000005450: 7D9A0226
	s_and_saveexec_b64 s[40:41], vcc                           // 000000005454: BEA8206A
	s_cbranch_execz 431                                        // 000000005458: BF8801AF <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1018>
	v_cmp_gt_i32_e32 vcc, v7, v6                               // 00000000545C: 7D880D07
	v_mov_b32_e32 v10, 0                                       // 000000005460: 7E140280
	v_mov_b32_e32 v11, 0                                       // 000000005464: 7E160280
	v_mov_b32_e32 v12, 0                                       // 000000005468: 7E180280
	v_mov_b32_e32 v13, 0                                       // 00000000546C: 7E1A0280
	v_mov_b32_e32 v14, 0                                       // 000000005470: 7E1C0280
	v_mov_b32_e32 v15, 0                                       // 000000005474: 7E1E0280
	v_mov_b32_e32 v16, 0                                       // 000000005478: 7E200280
	v_mov_b32_e32 v17, 0                                       // 00000000547C: 7E220280
	s_and_saveexec_b64 s[42:43], vcc                           // 000000005480: BEAA206A
	s_cbranch_execz 284                                        // 000000005484: BF88011C <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xdf8>
	v_add_co_u32_e32 v8, vcc, 32, v2                           // 000000005488: 321004A0
	s_ashr_i32 s45, s23, 31                                    // 00000000548C: 902D9F17
	s_mov_b32 s44, s23                                         // 000000005490: BEAC0017
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005494: 38120680
	v_cmp_gt_u64_e64 s[6:7], s[44:45], v[8:9]                  // 000000005498: D0EC0006 0002102C
	v_add_co_u32_e32 v8, vcc, 64, v2                           // 0000000054A0: 321004C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000054A4: 38120680
	v_cmp_gt_u64_e64 s[8:9], s[44:45], v[8:9]                  // 0000000054A8: D0EC0008 0002102C
	v_add_co_u32_e32 v8, vcc, 0x60, v2                         // 0000000054B0: 321004FF 00000060
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000054B8: 38120680
	v_cmp_gt_u64_e64 s[10:11], s[44:45], v[8:9]                // 0000000054BC: D0EC000A 0002102C
	v_add_co_u32_e32 v8, vcc, 0x80, v2                         // 0000000054C4: 321004FF 00000080
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000054CC: 38120680
	v_cmp_gt_u64_e64 s[12:13], s[44:45], v[8:9]                // 0000000054D0: D0EC000C 0002102C
	v_add_co_u32_e32 v8, vcc, 0xa0, v2                         // 0000000054D8: 321004FF 000000A0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000054E0: 38120680
	v_cmp_gt_u64_e64 s[14:15], s[44:45], v[8:9]                // 0000000054E4: D0EC000E 0002102C
	v_add_co_u32_e32 v8, vcc, 0xc0, v2                         // 0000000054EC: 321004FF 000000C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 0000000054F4: 38120680
	v_cmp_gt_u64_e64 s[16:17], s[44:45], v[8:9]                // 0000000054F8: D0EC0010 0002102C
	v_add_co_u32_e32 v8, vcc, 0xe0, v2                         // 000000005500: 321004FF 000000E0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005508: 38120680
	v_cmp_gt_u64_e64 s[4:5], s[44:45], v[2:3]                  // 00000000550C: D0EC0004 0002042C
	v_cmp_gt_u64_e32 vcc, s[44:45], v[8:9]                     // 000000005514: 7DD8102C
	s_mov_b64 s[46:47], 0                                      // 000000005518: BEAE0180
	v_mov_b32_e32 v17, 0                                       // 00000000551C: 7E220280
	v_mov_b32_e32 v16, 0                                       // 000000005520: 7E200280
	v_mov_b32_e32 v15, 0                                       // 000000005524: 7E1E0280
	v_mov_b32_e32 v14, 0                                       // 000000005528: 7E1C0280
	v_mov_b32_e32 v13, 0                                       // 00000000552C: 7E1A0280
	v_mov_b32_e32 v12, 0                                       // 000000005530: 7E180280
	v_mov_b32_e32 v11, 0                                       // 000000005534: 7E160280
	v_mov_b32_e32 v10, 0                                       // 000000005538: 7E140280
	v_mov_b32_e32 v18, v6                                      // 00000000553C: 7E240306
	s_branch 8                                                 // 000000005540: BF820008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xa64>
	s_or_b64 exec, exec, s[50:51]                              // 000000005544: 87FE327E
	s_or_b64 exec, exec, s[48:49]                              // 000000005548: 87FE307E
	v_add_u32_e32 v18, v19, v18                                // 00000000554C: 68242513
	v_cmp_ge_i32_e64 s[18:19], v18, v7                         // 000000005550: D0C60012 00020F12
	s_or_b64 s[46:47], s[18:19], s[46:47]                      // 000000005558: 87AE2E12
	s_andn2_b64 exec, exec, s[46:47]                           // 00000000555C: 89FE2E7E
	s_cbranch_execz 228                                        // 000000005560: BF8800E4 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xdf4>
	v_sub_u32_e32 v8, v7, v18                                  // 000000005564: 6A102507
	v_min_i32_e32 v19, 32, v8                                  // 000000005568: 182610A0
	v_cmp_lt_i32_e64 s[18:19], v0, v19                         // 00000000556C: D0C10012 00022700
	s_waitcnt vmcnt(1)                                         // 000000005574: BF8C0F71
	v_mov_b32_e32 v20, 0                                       // 000000005578: 7E280280
	s_waitcnt vmcnt(0)                                         // 00000000557C: BF8C0F70
	v_mov_b32_e32 v21, 0                                       // 000000005580: 7E2A0280
	s_and_saveexec_b64 s[48:49], s[18:19]                      // 000000005584: BEB02012
	s_cbranch_execz 20                                         // 000000005588: BF880014 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xadc>
	v_add_u32_e32 v20, v18, v0                                 // 00000000558C: 68280112
	v_ashrrev_i32_e32 v21, 31, v20                             // 000000005590: 222A289F
	v_lshlrev_b64 v[21:22], 2, v[20:21]                        // 000000005594: D28F0015 00022882
	v_mov_b32_e32 v9, s25                                      // 00000000559C: 7E120219
	v_add_co_u32_e64 v23, s[18:19], s24, v21                   // 0000000055A0: D1191217 00022A18
	s_waitcnt lgkmcnt(0)                                       // 0000000055A8: BF8CC07F
	v_addc_co_u32_e64 v24, s[18:19], v9, v22, s[18:19]         // 0000000055AC: D11C1218 004A2D09
	v_mov_b32_e32 v9, s27                                      // 0000000055B4: 7E12021B
	v_add_co_u32_e64 v21, s[18:19], s26, v21                   // 0000000055B8: D1191215 00022A1A
	v_addc_co_u32_e64 v22, s[18:19], v9, v22, s[18:19]         // 0000000055C0: D11C1216 004A2D09
	global_load_dword v20, v[23:24], off                       // 0000000055C8: DC508000 147F0017
	s_nop 0                                                    // 0000000055D0: BF800000
	global_load_dword v21, v[21:22], off                       // 0000000055D4: DC508000 157F0015
	s_or_b64 exec, exec, s[48:49]                              // 0000000055DC: 87FE307E
	v_cmp_lt_i32_e64 s[18:19], 0, v8                           // 0000000055E0: D0C10012 00021080
	s_and_saveexec_b64 s[48:49], s[18:19]                      // 0000000055E8: BEB02012
	s_cbranch_execz 65494                                      // 0000000055EC: BF88FFD6 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xa48>
	v_mbcnt_lo_u32_b32 v8, -1, 0                               // 0000000055F0: D28C0008 000100C1
	v_mbcnt_hi_u32_b32 v8, -1, v8                              // 0000000055F8: D28D0008 000210C1
	s_mov_b32 s33, 0                                           // 000000005600: BEA10080
	v_and_b32_e32 v22, 32, v8                                  // 000000005604: 262C10A0
	v_max_i32_e32 v23, 1, v19                                  // 000000005608: 1A2E2681
	s_mov_b64 s[50:51], 0                                      // 00000000560C: BEB20180
	s_branch 7                                                 // 000000005610: BF820007 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb30>
	s_or_b64 exec, exec, s[52:53]                              // 000000005614: 87FE347E
	s_add_i32 s33, s33, 1                                      // 000000005618: 81218121
	v_cmp_eq_u32_e64 s[18:19], s33, v23                        // 00000000561C: D0CA0012 00022E21
	s_or_b64 s[50:51], s[18:19], s[50:51]                      // 000000005624: 87B23212
	s_andn2_b64 exec, exec, s[50:51]                           // 000000005628: 89FE327E
	s_cbranch_execz 65477                                      // 00000000562C: BF88FFC5 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xa44>
	v_or_b32_e32 v8, s33, v22                                  // 000000005630: 28102C21
	v_lshlrev_b32_e32 v8, 2, v8                                // 000000005634: 24101082
	s_waitcnt vmcnt(1)                                         // 000000005638: BF8C0F71
	ds_bpermute_b32 v9, v8, v20                                // 00000000563C: D87E0000 09001408
	s_waitcnt vmcnt(0) lgkmcnt(1)                              // 000000005644: BF8C0170
	ds_bpermute_b32 v24, v8, v21                               // 000000005648: D87E0000 18001508
	s_waitcnt lgkmcnt(1)                                       // 000000005650: BF8CC17F
	v_mad_i64_i32 v[8:9], s[18:19], v9, s44, 0                 // 000000005654: D1E91208 02005909
	s_and_saveexec_b64 s[52:53], s[4:5]                        // 00000000565C: BEB42004
	s_cbranch_execnz 22                                        // 000000005660: BF890016 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xbbc>
	s_or_b64 exec, exec, s[52:53]                              // 000000005664: 87FE347E
	s_and_saveexec_b64 s[52:53], s[6:7]                        // 000000005668: BEB42006
	s_cbranch_execnz 37                                        // 00000000566C: BF890025 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xc04>
	s_or_b64 exec, exec, s[52:53]                              // 000000005670: 87FE347E
	s_and_saveexec_b64 s[52:53], s[8:9]                        // 000000005674: BEB42008
	s_cbranch_execnz 52                                        // 000000005678: BF890034 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xc4c>
	s_or_b64 exec, exec, s[52:53]                              // 00000000567C: 87FE347E
	s_and_saveexec_b64 s[52:53], s[10:11]                      // 000000005680: BEB4200A
	s_cbranch_execnz 67                                        // 000000005684: BF890043 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xc94>
	s_or_b64 exec, exec, s[52:53]                              // 000000005688: 87FE347E
	s_and_saveexec_b64 s[52:53], s[12:13]                      // 00000000568C: BEB4200C
	s_cbranch_execnz 82                                        // 000000005690: BF890052 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xcdc>
	s_or_b64 exec, exec, s[52:53]                              // 000000005694: 87FE347E
	s_and_saveexec_b64 s[52:53], s[14:15]                      // 000000005698: BEB4200E
	s_cbranch_execnz 97                                        // 00000000569C: BF890061 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xd24>
	s_or_b64 exec, exec, s[52:53]                              // 0000000056A0: 87FE347E
	s_and_saveexec_b64 s[52:53], s[16:17]                      // 0000000056A4: BEB42010
	s_cbranch_execnz 112                                       // 0000000056A8: BF890070 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xd6c>
	s_or_b64 exec, exec, s[52:53]                              // 0000000056AC: 87FE347E
	s_and_saveexec_b64 s[52:53], vcc                           // 0000000056B0: BEB4206A
	s_cbranch_execz 65495                                      // 0000000056B4: BF88FFD7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb14>
	s_branch 126                                               // 0000000056B8: BF82007E <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xdb4>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 0000000056BC: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 0000000056C4: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 0000000056CC: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 0000000056D4: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 0000000056D8: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 0000000056E0: D11C121A 004A351B
	global_load_dword v25, v[25:26], off                       // 0000000056E8: DC508000 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000056F0: BF8C0070
	v_fmac_f32_e32 v17, v25, v24                               // 0000000056F4: 76223119
	s_or_b64 exec, exec, s[52:53]                              // 0000000056F8: 87FE347E
	s_and_saveexec_b64 s[52:53], s[6:7]                        // 0000000056FC: BEB42006
	s_cbranch_execz 65499                                      // 000000005700: BF88FFDB <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb70>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 000000005704: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 00000000570C: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000005714: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 00000000571C: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 000000005720: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 000000005728: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:128            // 000000005730: DC508080 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005738: BF8C0070
	v_fmac_f32_e32 v16, v25, v24                               // 00000000573C: 76203119
	s_or_b64 exec, exec, s[52:53]                              // 000000005740: 87FE347E
	s_and_saveexec_b64 s[52:53], s[8:9]                        // 000000005744: BEB42008
	s_cbranch_execz 65484                                      // 000000005748: BF88FFCC <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb7c>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 00000000574C: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 000000005754: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 00000000575C: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000005764: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 000000005768: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 000000005770: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:256            // 000000005778: DC508100 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005780: BF8C0070
	v_fmac_f32_e32 v15, v25, v24                               // 000000005784: 761E3119
	s_or_b64 exec, exec, s[52:53]                              // 000000005788: 87FE347E
	s_and_saveexec_b64 s[52:53], s[10:11]                      // 00000000578C: BEB4200A
	s_cbranch_execz 65469                                      // 000000005790: BF88FFBD <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb88>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 000000005794: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 00000000579C: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 0000000057A4: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 0000000057AC: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 0000000057B0: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 0000000057B8: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:384            // 0000000057C0: DC508180 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000057C8: BF8C0070
	v_fmac_f32_e32 v14, v25, v24                               // 0000000057CC: 761C3119
	s_or_b64 exec, exec, s[52:53]                              // 0000000057D0: 87FE347E
	s_and_saveexec_b64 s[52:53], s[12:13]                      // 0000000057D4: BEB4200C
	s_cbranch_execz 65454                                      // 0000000057D8: BF88FFAE <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb94>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 0000000057DC: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 0000000057E4: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 0000000057EC: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 0000000057F4: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 0000000057F8: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 000000005800: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:512            // 000000005808: DC508200 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005810: BF8C0070
	v_fmac_f32_e32 v13, v25, v24                               // 000000005814: 761A3119
	s_or_b64 exec, exec, s[52:53]                              // 000000005818: 87FE347E
	s_and_saveexec_b64 s[52:53], s[14:15]                      // 00000000581C: BEB4200E
	s_cbranch_execz 65439                                      // 000000005820: BF88FF9F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xba0>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 000000005824: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 00000000582C: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 000000005834: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 00000000583C: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 000000005840: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 000000005848: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:640            // 000000005850: DC508280 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000005858: BF8C0070
	v_fmac_f32_e32 v12, v25, v24                               // 00000000585C: 76183119
	s_or_b64 exec, exec, s[52:53]                              // 000000005860: 87FE347E
	s_and_saveexec_b64 s[52:53], s[16:17]                      // 000000005864: BEB42010
	s_cbranch_execz 65424                                      // 000000005868: BF88FF90 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xbac>
	v_add_co_u32_e64 v25, s[18:19], v8, v2                     // 00000000586C: D1191219 00020508
	v_addc_co_u32_e64 v26, s[18:19], v9, v3, s[18:19]          // 000000005874: D11C121A 004A0709
	v_lshlrev_b64 v[25:26], 2, v[25:26]                        // 00000000587C: D28F0019 00023282
	v_mov_b32_e32 v27, s29                                     // 000000005884: 7E36021D
	v_add_co_u32_e64 v25, s[18:19], s28, v25                   // 000000005888: D1191219 0002321C
	v_addc_co_u32_e64 v26, s[18:19], v27, v26, s[18:19]        // 000000005890: D11C121A 004A351B
	global_load_dword v25, v[25:26], off offset:768            // 000000005898: DC508300 197F0019
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000058A0: BF8C0070
	v_fmac_f32_e32 v11, v25, v24                               // 0000000058A4: 76163119
	s_or_b64 exec, exec, s[52:53]                              // 0000000058A8: 87FE347E
	s_and_saveexec_b64 s[52:53], vcc                           // 0000000058AC: BEB4206A
	s_cbranch_execz 65368                                      // 0000000058B0: BF88FF58 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb14>
	v_add_co_u32_e64 v8, s[18:19], v8, v2                      // 0000000058B4: D1191208 00020508
	v_addc_co_u32_e64 v9, s[18:19], v9, v3, s[18:19]           // 0000000058BC: D11C1209 004A0709
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 0000000058C4: D28F0008 00021082
	v_mov_b32_e32 v25, s29                                     // 0000000058CC: 7E32021D
	v_add_co_u32_e64 v8, s[18:19], s28, v8                     // 0000000058D0: D1191208 0002101C
	v_addc_co_u32_e64 v9, s[18:19], v25, v9, s[18:19]          // 0000000058D8: D11C1209 004A1319
	global_load_dword v8, v[8:9], off offset:896               // 0000000058E0: DC508380 087F0008
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000058E8: BF8C0070
	v_fmac_f32_e32 v10, v8, v24                                // 0000000058EC: 76143108
	s_branch 65352                                             // 0000000058F0: BF82FF48 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xb14>
	s_or_b64 exec, exec, s[46:47]                              // 0000000058F4: 87FE2E7E
	s_or_b64 exec, exec, s[42:43]                              // 0000000058F8: 87FE2A7E
	s_and_b64 exec, exec, s[0:1]                               // 0000000058FC: 86FE007E
	s_cbranch_execz 133                                        // 000000005900: BF880085 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1018>
	s_ashr_i32 s5, s23, 31                                     // 000000005904: 90059F17
	v_mul_lo_u32 v18, v5, s23                                  // 000000005908: D2850012 00002F05
	v_mul_lo_u32 v19, v4, s5                                   // 000000005910: D2850013 00000B04
	v_mad_u64_u32 v[8:9], s[6:7], v4, s23, 0                   // 000000005918: D1E80608 02002F04
	s_mov_b32 s4, s23                                          // 000000005920: BE840017
	v_cmp_gt_u64_e32 vcc, s[4:5], v[2:3]                       // 000000005924: 7DD80404
	v_add3_u32 v9, v9, v19, v18                                // 000000005928: D1FF0009 044A2709
	s_and_saveexec_b64 s[6:7], vcc                             // 000000005930: BE86206A
	s_cbranch_execz 10                                         // 000000005934: BF88000A <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xe60>
	v_add_co_u32_e32 v18, vcc, v8, v2                          // 000000005938: 32240508
	v_addc_co_u32_e32 v19, vcc, v9, v3, vcc                    // 00000000593C: 38260709
	v_lshlrev_b64 v[18:19], 2, v[18:19]                        // 000000005940: D28F0012 00022482
	s_waitcnt vmcnt(1)                                         // 000000005948: BF8C0F71
	v_mov_b32_e32 v20, s21                                     // 00000000594C: 7E280215
	v_add_co_u32_e32 v18, vcc, s20, v18                        // 000000005950: 32242414
	v_addc_co_u32_e32 v19, vcc, v20, v19, vcc                  // 000000005954: 38262714
	global_store_dword v[18:19], v17, off                      // 000000005958: DC708000 007F1112
	s_or_b64 exec, exec, s[6:7]                                // 000000005960: 87FE067E
	v_add_co_u32_e32 v17, vcc, 32, v2                          // 000000005964: 322204A0
	v_addc_co_u32_e32 v18, vcc, 0, v3, vcc                     // 000000005968: 38240680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[17:18]                     // 00000000596C: 7DD82204
	s_and_saveexec_b64 s[6:7], vcc                             // 000000005970: BE86206A
	s_cbranch_execz 9                                          // 000000005974: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xe9c>
	v_add_co_u32_e32 v17, vcc, v8, v2                          // 000000005978: 32220508
	v_addc_co_u32_e32 v18, vcc, v9, v3, vcc                    // 00000000597C: 38240709
	v_lshlrev_b64 v[17:18], 2, v[17:18]                        // 000000005980: D28F0011 00022282
	v_mov_b32_e32 v19, s21                                     // 000000005988: 7E260215
	v_add_co_u32_e32 v17, vcc, s20, v17                        // 00000000598C: 32222214
	v_addc_co_u32_e32 v18, vcc, v19, v18, vcc                  // 000000005990: 38242513
	global_store_dword v[17:18], v16, off offset:128           // 000000005994: DC708080 007F1011
	s_or_b64 exec, exec, s[6:7]                                // 00000000599C: 87FE067E
	v_add_co_u32_e32 v16, vcc, 64, v2                          // 0000000059A0: 322004C0
	v_addc_co_u32_e32 v17, vcc, 0, v3, vcc                     // 0000000059A4: 38220680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[16:17]                     // 0000000059A8: 7DD82004
	s_and_saveexec_b64 s[6:7], vcc                             // 0000000059AC: BE86206A
	s_cbranch_execz 9                                          // 0000000059B0: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xed8>
	v_add_co_u32_e32 v16, vcc, v8, v2                          // 0000000059B4: 32200508
	v_addc_co_u32_e32 v17, vcc, v9, v3, vcc                    // 0000000059B8: 38220709
	v_lshlrev_b64 v[16:17], 2, v[16:17]                        // 0000000059BC: D28F0010 00022082
	v_mov_b32_e32 v18, s21                                     // 0000000059C4: 7E240215
	v_add_co_u32_e32 v16, vcc, s20, v16                        // 0000000059C8: 32202014
	v_addc_co_u32_e32 v17, vcc, v18, v17, vcc                  // 0000000059CC: 38222312
	global_store_dword v[16:17], v15, off offset:256           // 0000000059D0: DC708100 007F0F10
	s_or_b64 exec, exec, s[6:7]                                // 0000000059D8: 87FE067E
	v_add_co_u32_e32 v15, vcc, 0x60, v2                        // 0000000059DC: 321E04FF 00000060
	v_addc_co_u32_e32 v16, vcc, 0, v3, vcc                     // 0000000059E4: 38200680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[15:16]                     // 0000000059E8: 7DD81E04
	s_and_saveexec_b64 s[6:7], vcc                             // 0000000059EC: BE86206A
	s_cbranch_execz 9                                          // 0000000059F0: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xf18>
	v_add_co_u32_e32 v15, vcc, v8, v2                          // 0000000059F4: 321E0508
	v_addc_co_u32_e32 v16, vcc, v9, v3, vcc                    // 0000000059F8: 38200709
	v_lshlrev_b64 v[15:16], 2, v[15:16]                        // 0000000059FC: D28F000F 00021E82
	v_mov_b32_e32 v17, s21                                     // 000000005A04: 7E220215
	v_add_co_u32_e32 v15, vcc, s20, v15                        // 000000005A08: 321E1E14
	v_addc_co_u32_e32 v16, vcc, v17, v16, vcc                  // 000000005A0C: 38202111
	global_store_dword v[15:16], v14, off offset:384           // 000000005A10: DC708180 007F0E0F
	s_or_b64 exec, exec, s[6:7]                                // 000000005A18: 87FE067E
	v_add_co_u32_e32 v14, vcc, 0x80, v2                        // 000000005A1C: 321C04FF 00000080
	v_addc_co_u32_e32 v15, vcc, 0, v3, vcc                     // 000000005A24: 381E0680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[14:15]                     // 000000005A28: 7DD81C04
	s_and_saveexec_b64 s[6:7], vcc                             // 000000005A2C: BE86206A
	s_cbranch_execz 9                                          // 000000005A30: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xf58>
	v_add_co_u32_e32 v14, vcc, v8, v2                          // 000000005A34: 321C0508
	v_addc_co_u32_e32 v15, vcc, v9, v3, vcc                    // 000000005A38: 381E0709
	v_lshlrev_b64 v[14:15], 2, v[14:15]                        // 000000005A3C: D28F000E 00021C82
	v_mov_b32_e32 v16, s21                                     // 000000005A44: 7E200215
	v_add_co_u32_e32 v14, vcc, s20, v14                        // 000000005A48: 321C1C14
	v_addc_co_u32_e32 v15, vcc, v16, v15, vcc                  // 000000005A4C: 381E1F10
	global_store_dword v[14:15], v13, off offset:512           // 000000005A50: DC708200 007F0D0E
	s_or_b64 exec, exec, s[6:7]                                // 000000005A58: 87FE067E
	v_add_co_u32_e32 v13, vcc, 0xa0, v2                        // 000000005A5C: 321A04FF 000000A0
	v_addc_co_u32_e32 v14, vcc, 0, v3, vcc                     // 000000005A64: 381C0680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[13:14]                     // 000000005A68: 7DD81A04
	s_and_saveexec_b64 s[6:7], vcc                             // 000000005A6C: BE86206A
	s_cbranch_execz 9                                          // 000000005A70: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xf98>
	v_add_co_u32_e32 v13, vcc, v8, v2                          // 000000005A74: 321A0508
	v_addc_co_u32_e32 v14, vcc, v9, v3, vcc                    // 000000005A78: 381C0709
	v_lshlrev_b64 v[13:14], 2, v[13:14]                        // 000000005A7C: D28F000D 00021A82
	v_mov_b32_e32 v15, s21                                     // 000000005A84: 7E1E0215
	v_add_co_u32_e32 v13, vcc, s20, v13                        // 000000005A88: 321A1A14
	v_addc_co_u32_e32 v14, vcc, v15, v14, vcc                  // 000000005A8C: 381C1D0F
	global_store_dword v[13:14], v12, off offset:640           // 000000005A90: DC708280 007F0C0D
	s_or_b64 exec, exec, s[6:7]                                // 000000005A98: 87FE067E
	v_add_co_u32_e32 v12, vcc, 0xc0, v2                        // 000000005A9C: 321804FF 000000C0
	v_addc_co_u32_e32 v13, vcc, 0, v3, vcc                     // 000000005AA4: 381A0680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[12:13]                     // 000000005AA8: 7DD81804
	s_and_saveexec_b64 s[6:7], vcc                             // 000000005AAC: BE86206A
	s_cbranch_execz 9                                          // 000000005AB0: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0xfd8>
	v_add_co_u32_e32 v12, vcc, v8, v2                          // 000000005AB4: 32180508
	v_addc_co_u32_e32 v13, vcc, v9, v3, vcc                    // 000000005AB8: 381A0709
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000005ABC: D28F000C 00021882
	v_mov_b32_e32 v14, s21                                     // 000000005AC4: 7E1C0215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000005AC8: 32181814
	v_addc_co_u32_e32 v13, vcc, v14, v13, vcc                  // 000000005ACC: 381A1B0E
	global_store_dword v[12:13], v11, off offset:768           // 000000005AD0: DC708300 007F0B0C
	s_or_b64 exec, exec, s[6:7]                                // 000000005AD8: 87FE067E
	v_add_co_u32_e32 v11, vcc, 0xe0, v2                        // 000000005ADC: 321604FF 000000E0
	v_addc_co_u32_e32 v12, vcc, 0, v3, vcc                     // 000000005AE4: 38180680
	v_cmp_gt_u64_e32 vcc, s[4:5], v[11:12]                     // 000000005AE8: 7DD81604
	s_and_b64 exec, exec, vcc                                  // 000000005AEC: 86FE6A7E
	s_cbranch_execz 9                                          // 000000005AF0: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1018>
	v_add_co_u32_e32 v8, vcc, v8, v2                           // 000000005AF4: 32100508
	v_addc_co_u32_e32 v9, vcc, v9, v3, vcc                     // 000000005AF8: 38120709
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 000000005AFC: D28F0008 00021082
	v_mov_b32_e32 v11, s21                                     // 000000005B04: 7E160215
	v_add_co_u32_e32 v8, vcc, s20, v8                          // 000000005B08: 32101014
	v_addc_co_u32_e32 v9, vcc, v11, v9, vcc                    // 000000005B0C: 3812130B
	global_store_dword v[8:9], v10, off offset:896             // 000000005B10: DC708380 007F0A08
	s_or_b64 exec, exec, s[40:41]                              // 000000005B18: 87FE287E
	s_mov_b32 s39, 0                                           // 000000005B1C: BEA70080
	s_lshl_b64 s[4:5], s[38:39], 2                             // 000000005B20: 8E848226
	s_add_u32 s4, s36, s4                                      // 000000005B24: 80040424
	s_addc_u32 s5, s37, s5                                     // 000000005B28: 82050525
	v_mad_i64_i32 v[8:9], s[6:7], s22, v1, 0                   // 000000005B2C: D1E90608 02020216
	s_load_dword s36, s[4:5], 0x0                              // 000000005B34: C0020902 00000000
	s_ashr_i32 s4, s22, 31                                     // 000000005B3C: 90049F16
	v_alignbit_b32 v10, v9, v8, 3                              // 000000005B40: D1CE000A 020E1109
	v_add_co_u32_e32 v8, vcc, s22, v8                          // 000000005B48: 32101016
	s_waitcnt lgkmcnt(0)                                       // 000000005B4C: BF8CC07F
	v_add_u32_e32 v30, s36, v10                                // 000000005B50: 683C1424
	v_mov_b32_e32 v10, s4                                      // 000000005B54: 7E140204
	v_addc_co_u32_e32 v9, vcc, v9, v10, vcc                    // 000000005B58: 38121509
	v_alignbit_b32 v8, v9, v8, 3                               // 000000005B5C: D1CE0008 020E1109
	v_add_u32_e32 v31, s36, v8                                 // 000000005B64: 683E1024
	v_mov_b32_e32 v8, 0                                        // 000000005B68: 7E100280
	v_mov_b32_e32 v9, 0                                        // 000000005B6C: 7E120280
	v_mov_b32_e32 v13, v9                                      // 000000005B70: 7E1A0309
	v_mov_b32_e32 v11, v9                                      // 000000005B74: 7E160309
	v_mov_b32_e32 v19, v9                                      // 000000005B78: 7E260309
	v_mov_b32_e32 v17, v9                                      // 000000005B7C: 7E220309
	v_mov_b32_e32 v23, v9                                      // 000000005B80: 7E2E0309
	s_waitcnt vmcnt(0)                                         // 000000005B84: BF8C0F70
	v_mov_b32_e32 v21, v9                                      // 000000005B88: 7E2A0309
	v_mov_b32_e32 v25, v9                                      // 000000005B8C: 7E320309
	v_mov_b32_e32 v15, v9                                      // 000000005B90: 7E1E0309
	v_cmp_gt_i32_e32 vcc, v31, v30                             // 000000005B94: 7D883D1F
	v_mov_b32_e32 v12, v8                                      // 000000005B98: 7E180308
	v_mov_b32_e32 v10, v8                                      // 000000005B9C: 7E140308
	v_mov_b32_e32 v18, v8                                      // 000000005BA0: 7E240308
	v_mov_b32_e32 v16, v8                                      // 000000005BA4: 7E200308
	v_mov_b32_e32 v22, v8                                      // 000000005BA8: 7E2C0308
	v_mov_b32_e32 v20, v8                                      // 000000005BAC: 7E280308
	v_mov_b32_e32 v24, v8                                      // 000000005BB0: 7E300308
	v_mov_b32_e32 v14, v8                                      // 000000005BB4: 7E1C0308
	s_and_saveexec_b64 s[40:41], vcc                           // 000000005BB8: BEA8206A
	s_cbranch_execz 342                                        // 000000005BBC: BF880156 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1618>
	v_add_co_u32_e32 v8, vcc, 32, v2                           // 000000005BC0: 321004A0
	s_ashr_i32 s43, s23, 31                                    // 000000005BC4: 902B9F17
	s_mov_b32 s42, s23                                         // 000000005BC8: BEAA0017
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005BCC: 38120680
	v_cmp_gt_u64_e64 s[6:7], s[42:43], v[8:9]                  // 000000005BD0: D0EC0006 0002102A
	v_add_co_u32_e32 v8, vcc, 64, v2                           // 000000005BD8: 321004C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005BDC: 38120680
	v_cmp_gt_u64_e64 s[8:9], s[42:43], v[8:9]                  // 000000005BE0: D0EC0008 0002102A
	v_add_co_u32_e32 v8, vcc, 0x60, v2                         // 000000005BE8: 321004FF 00000060
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005BF0: 38120680
	v_cmp_gt_u64_e64 s[10:11], s[42:43], v[8:9]                // 000000005BF4: D0EC000A 0002102A
	v_add_co_u32_e32 v8, vcc, 0x80, v2                         // 000000005BFC: 321004FF 00000080
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005C04: 38120680
	v_cmp_gt_u64_e64 s[12:13], s[42:43], v[8:9]                // 000000005C08: D0EC000C 0002102A
	v_add_co_u32_e32 v8, vcc, 0xa0, v2                         // 000000005C10: 321004FF 000000A0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005C18: 38120680
	v_cmp_gt_u64_e64 s[14:15], s[42:43], v[8:9]                // 000000005C1C: D0EC000E 0002102A
	v_add_co_u32_e32 v8, vcc, 0xc0, v2                         // 000000005C24: 321004FF 000000C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005C2C: 38120680
	v_cmp_gt_u64_e64 s[16:17], s[42:43], v[8:9]                // 000000005C30: D0EC0010 0002102A
	v_add_co_u32_e32 v8, vcc, 0xe0, v2                         // 000000005C38: 321004FF 000000E0
	v_mov_b32_e32 v14, 0                                       // 000000005C40: 7E1C0280
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000005C44: 38120680
	v_mov_b32_e32 v15, 0                                       // 000000005C48: 7E1E0280
	v_cmp_gt_u64_e64 s[4:5], s[42:43], v[2:3]                  // 000000005C4C: D0EC0004 0002042A
	v_cmp_gt_u64_e32 vcc, s[42:43], v[8:9]                     // 000000005C54: 7DD8102A
	v_mov_b32_e32 v25, v15                                     // 000000005C58: 7E32030F
	v_mov_b32_e32 v21, v15                                     // 000000005C5C: 7E2A030F
	v_mov_b32_e32 v23, v15                                     // 000000005C60: 7E2E030F
	v_mov_b32_e32 v17, v15                                     // 000000005C64: 7E22030F
	v_mov_b32_e32 v19, v15                                     // 000000005C68: 7E26030F
	v_mov_b32_e32 v10, v14                                     // 000000005C6C: 7E14030E
	v_mov_b32_e32 v12, v14                                     // 000000005C70: 7E18030E
	v_mov_b32_e32 v8, v14                                      // 000000005C74: 7E10030E
	s_mov_b64 s[44:45], 0                                      // 000000005C78: BEAC0180
	v_mov_b32_e32 v24, v14                                     // 000000005C7C: 7E30030E
	v_mov_b32_e32 v20, v14                                     // 000000005C80: 7E28030E
	v_mov_b32_e32 v22, v14                                     // 000000005C84: 7E2C030E
	v_mov_b32_e32 v16, v14                                     // 000000005C88: 7E20030E
	v_mov_b32_e32 v18, v14                                     // 000000005C8C: 7E24030E
	v_mov_b32_e32 v11, v15                                     // 000000005C90: 7E16030F
	v_mov_b32_e32 v13, v15                                     // 000000005C94: 7E1A030F
	v_mov_b32_e32 v9, v15                                      // 000000005C98: 7E12030F
	s_branch 8                                                 // 000000005C9C: BF820008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x11c0>
	s_or_b64 exec, exec, s[48:49]                              // 000000005CA0: 87FE307E
	s_or_b64 exec, exec, s[46:47]                              // 000000005CA4: 87FE2E7E
	v_add_u32_e32 v30, v32, v30                                // 000000005CA8: 683C3D20
	v_cmp_le_i32_e64 s[18:19], v31, v30                        // 000000005CAC: D0C30012 00023D1F
	s_or_b64 s[44:45], s[18:19], s[44:45]                      // 000000005CB4: 87AC2C12
	s_andn2_b64 exec, exec, s[44:45]                           // 000000005CB8: 89FE2C7E
	s_cbranch_execz 277                                        // 000000005CBC: BF880115 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1614>
	v_sub_u32_e32 v26, v31, v30                                // 000000005CC0: 6A343D1F
	v_min_i32_e32 v32, 32, v26                                 // 000000005CC4: 184034A0
	v_cmp_lt_i32_e64 s[18:19], v0, v32                         // 000000005CC8: D0C10012 00024100
	s_waitcnt vmcnt(1)                                         // 000000005CD0: BF8C0F71
	v_mov_b32_e32 v33, 0                                       // 000000005CD4: 7E420280
	s_waitcnt vmcnt(0)                                         // 000000005CD8: BF8C0F70
	v_mov_b32_e32 v34, 0                                       // 000000005CDC: 7E440280
	s_and_saveexec_b64 s[46:47], s[18:19]                      // 000000005CE0: BEAE2012
	s_cbranch_execz 19                                         // 000000005CE4: BF880013 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1234>
	v_add_u32_e32 v27, v30, v0                                 // 000000005CE8: 6836011E
	v_ashrrev_i32_e32 v28, 31, v27                             // 000000005CEC: 2238369F
	v_lshlrev_b64 v[27:28], 2, v[27:28]                        // 000000005CF0: D28F001B 00023682
	v_mov_b32_e32 v29, s25                                     // 000000005CF8: 7E3A0219
	v_add_co_u32_e64 v33, s[18:19], s24, v27                   // 000000005CFC: D1191221 00023618
	v_addc_co_u32_e64 v34, s[18:19], v29, v28, s[18:19]        // 000000005D04: D11C1222 004A391D
	v_mov_b32_e32 v29, s27                                     // 000000005D0C: 7E3A021B
	v_add_co_u32_e64 v27, s[18:19], s26, v27                   // 000000005D10: D119121B 0002361A
	v_addc_co_u32_e64 v28, s[18:19], v29, v28, s[18:19]        // 000000005D18: D11C121C 004A391D
	global_load_dword v33, v[33:34], off                       // 000000005D20: DC508000 217F0021
	s_nop 0                                                    // 000000005D28: BF800000
	global_load_dword v34, v[27:28], off                       // 000000005D2C: DC508000 227F001B
	s_or_b64 exec, exec, s[46:47]                              // 000000005D34: 87FE2E7E
	v_cmp_lt_i32_e64 s[18:19], 0, v26                          // 000000005D38: D0C10012 00023480
	s_and_saveexec_b64 s[46:47], s[18:19]                      // 000000005D40: BEAE2012
	s_cbranch_execz 65495                                      // 000000005D44: BF88FFD7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x11a4>
	v_mbcnt_lo_u32_b32 v26, -1, 0                              // 000000005D48: D28C001A 000100C1
	v_mbcnt_hi_u32_b32 v26, -1, v26                            // 000000005D50: D28D001A 000234C1
	s_mov_b32 s33, 0                                           // 000000005D58: BEA10080
	v_and_b32_e32 v35, 32, v26                                 // 000000005D5C: 264634A0
	v_max_i32_e32 v36, 1, v32                                  // 000000005D60: 1A484081
	s_mov_b64 s[48:49], 0                                      // 000000005D64: BEB00180
	s_branch 7                                                 // 000000005D68: BF820007 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1288>
	s_or_b64 exec, exec, s[50:51]                              // 000000005D6C: 87FE327E
	s_add_i32 s33, s33, 1                                      // 000000005D70: 81218121
	v_cmp_eq_u32_e64 s[18:19], s33, v36                        // 000000005D74: D0CA0012 00024821
	s_or_b64 s[48:49], s[18:19], s[48:49]                      // 000000005D7C: 87B03012
	s_andn2_b64 exec, exec, s[48:49]                           // 000000005D80: 89FE307E
	s_cbranch_execz 65478                                      // 000000005D84: BF88FFC6 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x11a0>
	v_or_b32_e32 v26, s33, v35                                 // 000000005D88: 28344621
	v_lshlrev_b32_e32 v26, 2, v26                              // 000000005D8C: 24343482
	s_waitcnt vmcnt(1)                                         // 000000005D90: BF8C0F71
	ds_bpermute_b32 v27, v26, v33                              // 000000005D94: D87E0000 1B00211A
	s_waitcnt vmcnt(0)                                         // 000000005D9C: BF8C0F70
	ds_bpermute_b32 v26, v26, v34                              // 000000005DA0: D87E0000 1A00221A
	s_waitcnt lgkmcnt(1)                                       // 000000005DA8: BF8CC17F
	v_mad_i64_i32 v[28:29], s[18:19], v27, s42, 0              // 000000005DAC: D1E9121C 0200551B
	s_waitcnt lgkmcnt(0)                                       // 000000005DB4: BF8CC07F
	v_cvt_f64_f32_e32 v[26:27], v26                            // 000000005DB8: 7E34211A
	s_and_saveexec_b64 s[50:51], s[4:5]                        // 000000005DBC: BEB22004
	s_cbranch_execnz 22                                        // 000000005DC0: BF890016 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x131c>
	s_or_b64 exec, exec, s[50:51]                              // 000000005DC4: 87FE327E
	s_and_saveexec_b64 s[50:51], s[6:7]                        // 000000005DC8: BEB22006
	s_cbranch_execnz 43                                        // 000000005DCC: BF89002B <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x137c>
	s_or_b64 exec, exec, s[50:51]                              // 000000005DD0: 87FE327E
	s_and_saveexec_b64 s[50:51], s[8:9]                        // 000000005DD4: BEB22008
	s_cbranch_execnz 64                                        // 000000005DD8: BF890040 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x13dc>
	s_or_b64 exec, exec, s[50:51]                              // 000000005DDC: 87FE327E
	s_and_saveexec_b64 s[50:51], s[10:11]                      // 000000005DE0: BEB2200A
	s_cbranch_execnz 85                                        // 000000005DE4: BF890055 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x143c>
	s_or_b64 exec, exec, s[50:51]                              // 000000005DE8: 87FE327E
	s_and_saveexec_b64 s[50:51], s[12:13]                      // 000000005DEC: BEB2200C
	s_cbranch_execnz 106                                       // 000000005DF0: BF89006A <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x149c>
	s_or_b64 exec, exec, s[50:51]                              // 000000005DF4: 87FE327E
	s_and_saveexec_b64 s[50:51], s[14:15]                      // 000000005DF8: BEB2200E
	s_cbranch_execnz 127                                       // 000000005DFC: BF89007F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x14fc>
	s_or_b64 exec, exec, s[50:51]                              // 000000005E00: 87FE327E
	s_and_saveexec_b64 s[50:51], s[16:17]                      // 000000005E04: BEB22010
	s_cbranch_execnz 148                                       // 000000005E08: BF890094 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x155c>
	s_or_b64 exec, exec, s[50:51]                              // 000000005E0C: 87FE327E
	s_and_saveexec_b64 s[50:51], vcc                           // 000000005E10: BEB2206A
	s_cbranch_execz 65493                                      // 000000005E14: BF88FFD5 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x126c>
	s_branch 168                                               // 000000005E18: BF8200A8 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x15bc>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 000000005E1C: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000005E24: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 000000005E2C: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000005E34: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000005E38: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000005E40: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off                       // 000000005E48: DC508000 257F0025
	s_waitcnt vmcnt(0)                                         // 000000005E50: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000005E54: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000005E58: D2810027 00024B1A
	v_fma_f64 v[14:15], v[26:27], v[37:38], v[14:15]           // 000000005E60: D1CC000E 043A4B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 000000005E68: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 000000005E70: 87FE327E
	s_and_saveexec_b64 s[50:51], s[6:7]                        // 000000005E74: BEB22006
	s_cbranch_execz 65493                                      // 000000005E78: BF88FFD5 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x12d0>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 000000005E7C: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000005E84: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 000000005E8C: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000005E94: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000005E98: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000005EA0: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:128            // 000000005EA8: DC508080 257F0025
	s_waitcnt vmcnt(0)                                         // 000000005EB0: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000005EB4: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000005EB8: D2810027 00024B1A
	v_fma_f64 v[24:25], v[26:27], v[37:38], v[24:25]           // 000000005EC0: D1CC0018 04624B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 000000005EC8: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 000000005ED0: 87FE327E
	s_and_saveexec_b64 s[50:51], s[8:9]                        // 000000005ED4: BEB22008
	s_cbranch_execz 65472                                      // 000000005ED8: BF88FFC0 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x12dc>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 000000005EDC: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000005EE4: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 000000005EEC: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000005EF4: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000005EF8: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000005F00: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:256            // 000000005F08: DC508100 257F0025
	s_waitcnt vmcnt(0)                                         // 000000005F10: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000005F14: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000005F18: D2810027 00024B1A
	v_fma_f64 v[20:21], v[26:27], v[37:38], v[20:21]           // 000000005F20: D1CC0014 04524B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 000000005F28: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 000000005F30: 87FE327E
	s_and_saveexec_b64 s[50:51], s[10:11]                      // 000000005F34: BEB2200A
	s_cbranch_execz 65451                                      // 000000005F38: BF88FFAB <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x12e8>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 000000005F3C: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000005F44: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 000000005F4C: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000005F54: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000005F58: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000005F60: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:384            // 000000005F68: DC508180 257F0025
	s_waitcnt vmcnt(0)                                         // 000000005F70: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000005F74: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000005F78: D2810027 00024B1A
	v_fma_f64 v[22:23], v[26:27], v[37:38], v[22:23]           // 000000005F80: D1CC0016 045A4B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 000000005F88: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 000000005F90: 87FE327E
	s_and_saveexec_b64 s[50:51], s[12:13]                      // 000000005F94: BEB2200C
	s_cbranch_execz 65430                                      // 000000005F98: BF88FF96 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x12f4>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 000000005F9C: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000005FA4: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 000000005FAC: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000005FB4: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000005FB8: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000005FC0: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:512            // 000000005FC8: DC508200 257F0025
	s_waitcnt vmcnt(0)                                         // 000000005FD0: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000005FD4: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000005FD8: D2810027 00024B1A
	v_fma_f64 v[16:17], v[26:27], v[37:38], v[16:17]           // 000000005FE0: D1CC0010 04424B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 000000005FE8: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 000000005FF0: 87FE327E
	s_and_saveexec_b64 s[50:51], s[14:15]                      // 000000005FF4: BEB2200E
	s_cbranch_execz 65409                                      // 000000005FF8: BF88FF81 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1300>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 000000005FFC: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000006004: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 00000000600C: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000006014: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000006018: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000006020: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:640            // 000000006028: DC508280 257F0025
	s_waitcnt vmcnt(0)                                         // 000000006030: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000006034: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000006038: D2810027 00024B1A
	v_fma_f64 v[18:19], v[26:27], v[37:38], v[18:19]           // 000000006040: D1CC0012 044A4B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 000000006048: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 000000006050: 87FE327E
	s_and_saveexec_b64 s[50:51], s[16:17]                      // 000000006054: BEB22010
	s_cbranch_execz 65388                                      // 000000006058: BF88FF6C <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x130c>
	v_add_co_u32_e64 v37, s[18:19], v2, v28                    // 00000000605C: D1191225 00023902
	v_addc_co_u32_e64 v38, s[18:19], v3, v29, s[18:19]         // 000000006064: D11C1226 004A3B03
	v_lshlrev_b64 v[37:38], 2, v[37:38]                        // 00000000606C: D28F0025 00024A82
	v_mov_b32_e32 v39, s29                                     // 000000006074: 7E4E021D
	v_add_co_u32_e64 v37, s[18:19], s28, v37                   // 000000006078: D1191225 00024A1C
	v_addc_co_u32_e64 v38, s[18:19], v39, v38, s[18:19]        // 000000006080: D11C1226 004A4D27
	global_load_dword v37, v[37:38], off offset:768            // 000000006088: DC508300 257F0025
	s_waitcnt vmcnt(0)                                         // 000000006090: BF8C0F70
	v_cvt_f64_f32_e32 v[37:38], v37                            // 000000006094: 7E4A2125
	v_mul_f64 v[39:40], v[26:27], v[37:38]                     // 000000006098: D2810027 00024B1A
	v_fma_f64 v[10:11], v[26:27], v[37:38], v[10:11]           // 0000000060A0: D1CC000A 042A4B1A
	v_add_f64 v[8:9], v[8:9], |v[39:40]|                       // 0000000060A8: D2800208 00024F08
	s_or_b64 exec, exec, s[50:51]                              // 0000000060B0: 87FE327E
	s_and_saveexec_b64 s[50:51], vcc                           // 0000000060B4: BEB2206A
	s_cbranch_execz 65324                                      // 0000000060B8: BF88FF2C <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x126c>
	v_add_co_u32_e64 v28, s[18:19], v2, v28                    // 0000000060BC: D119121C 00023902
	v_addc_co_u32_e64 v29, s[18:19], v3, v29, s[18:19]         // 0000000060C4: D11C121D 004A3B03
	v_lshlrev_b64 v[28:29], 2, v[28:29]                        // 0000000060CC: D28F001C 00023882
	v_mov_b32_e32 v37, s29                                     // 0000000060D4: 7E4A021D
	v_add_co_u32_e64 v28, s[18:19], s28, v28                   // 0000000060D8: D119121C 0002381C
	v_addc_co_u32_e64 v29, s[18:19], v37, v29, s[18:19]        // 0000000060E0: D11C121D 004A3B25
	global_load_dword v28, v[28:29], off offset:896            // 0000000060E8: DC508380 1C7F001C
	s_waitcnt vmcnt(0)                                         // 0000000060F0: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v28                            // 0000000060F4: 7E38211C
	v_mul_f64 v[37:38], v[26:27], v[28:29]                     // 0000000060F8: D2810025 0002391A
	v_fma_f64 v[12:13], v[26:27], v[28:29], v[12:13]           // 000000006100: D1CC000C 0432391A
	v_add_f64 v[8:9], v[8:9], |v[37:38]|                       // 000000006108: D2800208 00024B08
	s_branch 65302                                             // 000000006110: BF82FF16 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x126c>
	s_or_b64 exec, exec, s[44:45]                              // 000000006114: 87FE2C7E
	s_or_b64 exec, exec, s[40:41]                              // 000000006118: 87FE287E
	v_lshlrev_b32_e32 v26, 3, v0                               // 00000000611C: 24340083
	v_lshl_add_u32 v1, v1, 8, v26                              // 000000006120: D1FD0001 04691101
	ds_write2st64_b64 v1, v[14:15], v[24:25] offset1:4         // 000000006128: D89E0400 00180E01
	ds_write2st64_b64 v1, v[20:21], v[22:23] offset0:8 offset1:12// 000000006130: D89E0C08 00161401
	ds_write2st64_b64 v1, v[16:17], v[18:19] offset0:16 offset1:20// 000000006138: D89E1410 00121001
	ds_write2st64_b64 v1, v[10:11], v[12:13] offset0:24 offset1:28// 000000006140: D89E1C18 000C0A01
	ds_write_b64 v1, v[8:9] offset:16384                       // 000000006148: D89A4000 00000801
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000006150: BF8C0070
	s_barrier                                                  // 000000006154: BF8A0000
	s_waitcnt lgkmcnt(0)                                       // 000000006158: BF8CC07F
	s_and_saveexec_b64 s[4:5], s[2:3]                          // 00000000615C: BE842002
	s_cbranch_execz 908                                        // 000000006160: BF88038C <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2494>
	v_lshlrev_b32_e32 v1, 3, v0                                // 000000006164: 24020083
	v_add_u32_e32 v1, 0x4000, v1                               // 000000006168: 680202FF 00004000
	ds_read2_b64 v[8:11], v1 offset1:32                        // 000000006170: D8EE2000 08000001
	s_mov_b32 s15, 0x3cd00000                                  // 000000006178: BE8F00FF 3CD00000
	s_mov_b32 s14, 0                                           // 000000006180: BE8E0080
	s_add_u32 s48, s34, s38                                    // 000000006184: 80302622
	s_addc_u32 s6, s35, 0                                      // 000000006188: 82068023
	s_waitcnt lgkmcnt(0)                                       // 00000000618C: BF8CC07F
	v_add_f64 v[8:9], v[8:9], 0                                // 000000006190: D2800008 00010108
	s_ashr_i32 s3, s23, 31                                     // 000000006198: 90039F17
	s_mov_b32 s2, s23                                          // 00000000619C: BE820017
	s_mul_i32 s7, s48, s3                                      // 0000000061A0: 92070330
	s_mul_hi_u32 s8, s48, s23                                  // 0000000061A4: 96081730
	s_add_i32 s33, s8, s7                                      // 0000000061A8: 81210708
	s_mul_i32 s6, s6, s23                                      // 0000000061AC: 92061706
	v_cmp_gt_u64_e32 vcc, s[2:3], v[2:3]                       // 0000000061B0: 7DD80402
	v_add_f64 v[12:13], v[8:9], v[10:11]                       // 0000000061B4: D280000C 00021508
	ds_read2_b64 v[8:11], v1 offset0:64 offset1:96             // 0000000061BC: D8EE6040 08000001
	s_mov_b64 s[10:11], 0                                      // 0000000061C4: BE8A0180
	s_add_i32 s33, s33, s6                                     // 0000000061C8: 81210621
	s_mul_i32 s48, s48, s23                                    // 0000000061CC: 92301730
	s_mov_b64 s[6:7], -1                                       // 0000000061D0: BE8601C1
	s_mov_b64 s[8:9], -1                                       // 0000000061D4: BE8801C1
	s_waitcnt lgkmcnt(0)                                       // 0000000061D8: BF8CC07F
	v_add_f64 v[8:9], v[12:13], v[8:9]                         // 0000000061DC: D2800008 0002110C
	v_add_f64 v[12:13], v[8:9], v[10:11]                       // 0000000061E4: D280000C 00021508
	ds_read2_b64 v[8:11], v1 offset0:128 offset1:160           // 0000000061EC: D8EEA080 08000001
	s_waitcnt lgkmcnt(0)                                       // 0000000061F4: BF8CC07F
	v_add_f64 v[8:9], v[12:13], v[8:9]                         // 0000000061F8: D2800008 0002110C
	v_add_f64 v[12:13], v[8:9], v[10:11]                       // 000000006200: D280000C 00021508
	ds_read2_b64 v[8:11], v1 offset0:192 offset1:224           // 000000006208: D8EEE0C0 08000001
	s_waitcnt lgkmcnt(0)                                       // 000000006210: BF8CC07F
	v_add_f64 v[8:9], v[12:13], v[8:9]                         // 000000006214: D2800008 0002110C
	v_cvt_f64_i32_e32 v[12:13], s22                            // 00000000621C: 7E180816
	v_mul_f64 v[12:13], v[12:13], s[14:15]                     // 000000006220: D281000C 00001D0C
	v_add_f64 v[8:9], v[8:9], v[10:11]                         // 000000006228: D2800008 00021508
	v_mul_f64 v[8:9], v[12:13], v[8:9]                         // 000000006230: D2810008 0002110C
	s_and_saveexec_b64 s[12:13], vcc                           // 000000006238: BE8C206A
	s_cbranch_execz 64                                         // 00000000623C: BF880040 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1840>
	v_lshlrev_b32_e32 v1, 3, v0                                // 000000006240: 24020083
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000006244: D8EE2000 0A000001
	s_mov_b32 s15, 0x3e700000                                  // 00000000624C: BE8F00FF 3E700000
	s_mov_b32 s8, 0xd2f1a9fc                                   // 000000006254: BE8800FF D2F1A9FC
	s_mov_b32 s9, 0x3f40624d                                   // 00000000625C: BE8900FF 3F40624D
	s_waitcnt lgkmcnt(0)                                       // 000000006264: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 000000006268: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000006270: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000006278: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006280: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006284: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 00000000628C: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 000000006294: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 00000000629C: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000062A0: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000062A8: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 0000000062B0: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000062B8: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000062BC: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 0000000062C4: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 0000000062CC: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[14:15], v[8:9]             // 0000000062D4: D1CC000C 04201D0C
	s_mov_b32 s15, 0x36a00000                                  // 0000000062DC: BE8F00FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[14:15]                     // 0000000062E4: D280000C 00001D0C
	s_mov_b64 s[14:15], -1                                     // 0000000062EC: BE8E01C1
	v_cmp_ge_f64_e32 vcc, s[8:9], v[12:13]                     // 0000000062F0: 7CCC1808
	s_mov_b64 s[8:9], 0                                        // 0000000062F4: BE880180
	s_and_saveexec_b64 s[10:11], vcc                           // 0000000062F8: BE8A206A
	s_cbranch_execz 13                                         // 0000000062FC: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1834>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000006300: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 000000006304: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 000000006308: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 00000000630C: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000006310: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 000000006318: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 00000000631C: 32141414
	s_mov_b64 s[8:9], exec                                     // 000000006320: BE88017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 000000006324: 3816170C
	s_xor_b64 s[14:15], exec, -1                               // 000000006328: 888EC17E
	global_store_dword v[10:11], v1, off                       // 00000000632C: DC708000 007F010A
	s_or_b64 exec, exec, s[10:11]                              // 000000006334: 87FE0A7E
	s_orn2_b64 s[8:9], s[8:9], exec                            // 000000006338: 8A887E08
	s_and_b64 s[10:11], s[14:15], exec                         // 00000000633C: 868A7E0E
	s_or_b64 exec, exec, s[12:13]                              // 000000006340: 87FE0C7E
	v_add_co_u32_e32 v10, vcc, 32, v2                          // 000000006344: 321404A0
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 000000006348: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 00000000634C: 7DD81402
	s_and_saveexec_b64 s[12:13], vcc                           // 000000006350: BE8C206A
	s_cbranch_execz 69                                         // 000000006354: BF880045 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x196c>
	v_lshlrev_b32_e32 v1, 3, v0                                // 000000006358: 24020083
	v_add_u32_e32 v1, 0x800, v1                                // 00000000635C: 680202FF 00000800
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000006364: D8EE2000 0A000001
	s_mov_b32 s7, 0x3e700000                                   // 00000000636C: BE8700FF 3E700000
	s_mov_b32 s6, 0                                            // 000000006374: BE860080
	s_mov_b64 s[16:17], -1                                     // 000000006378: BE9001C1
	s_waitcnt lgkmcnt(0)                                       // 00000000637C: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 000000006380: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000006388: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000006390: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006398: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 00000000639C: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000063A4: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 0000000063AC: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000063B4: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000063B8: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000063C0: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 0000000063C8: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000063D0: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000063D4: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 0000000063DC: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 0000000063E4: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[6:7], v[8:9]               // 0000000063EC: D1CC000C 04200D0C
	s_mov_b32 s7, 0x36a00000                                   // 0000000063F4: BE8700FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[6:7]                       // 0000000063FC: D280000C 00000D0C
	s_mov_b32 s6, 0xd2f1a9fc                                   // 000000006404: BE8600FF D2F1A9FC
	s_mov_b32 s7, 0x3f40624d                                   // 00000000640C: BE8700FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[6:7], v[12:13]                     // 000000006414: 7CCC1806
	s_mov_b64 s[6:7], 0                                        // 000000006418: BE860180
	s_and_saveexec_b64 s[14:15], vcc                           // 00000000641C: BE8E206A
	s_cbranch_execz 13                                         // 000000006420: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1958>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000006424: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 000000006428: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 00000000642C: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 000000006430: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000006434: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 00000000643C: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 000000006440: 32141414
	s_mov_b64 s[6:7], exec                                     // 000000006444: BE86017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 000000006448: 3816170C
	s_orn2_b64 s[16:17], s[10:11], exec                        // 00000000644C: 8A907E0A
	global_store_dword v[10:11], v1, off offset:128            // 000000006450: DC708080 007F010A
	s_or_b64 exec, exec, s[14:15]                              // 000000006458: 87FE0E7E
	s_andn2_b64 s[10:11], s[10:11], exec                       // 00000000645C: 898A7E0A
	s_and_b64 s[14:15], s[16:17], exec                         // 000000006460: 868E7E10
	s_orn2_b64 s[6:7], s[6:7], exec                            // 000000006464: 8A867E06
	s_or_b64 s[10:11], s[10:11], s[14:15]                      // 000000006468: 878A0E0A
	s_or_b64 exec, exec, s[12:13]                              // 00000000646C: 87FE0C7E
	v_add_co_u32_e32 v10, vcc, 64, v2                          // 000000006470: 321404C0
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 000000006474: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 000000006478: 7DD81402
	s_mov_b64 s[12:13], -1                                     // 00000000647C: BE8C01C1
	s_mov_b64 s[14:15], -1                                     // 000000006480: BE8E01C1
	s_and_saveexec_b64 s[16:17], vcc                           // 000000006484: BE90206A
	s_cbranch_execz 69                                         // 000000006488: BF880045 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1aa0>
	v_lshlrev_b32_e32 v1, 3, v0                                // 00000000648C: 24020083
	v_add_u32_e32 v1, 0x1000, v1                               // 000000006490: 680202FF 00001000
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000006498: D8EE2000 0A000001
	s_mov_b32 s15, 0x3e700000                                  // 0000000064A0: BE8F00FF 3E700000
	s_mov_b32 s14, 0                                           // 0000000064A8: BE8E0080
	s_mov_b64 s[34:35], -1                                     // 0000000064AC: BEA201C1
	s_waitcnt lgkmcnt(0)                                       // 0000000064B0: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 0000000064B4: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000064BC: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 0000000064C4: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000064CC: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000064D0: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000064D8: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 0000000064E0: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000064E8: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000064EC: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000064F4: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 0000000064FC: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006504: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006508: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 000000006510: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 000000006518: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[14:15], v[8:9]             // 000000006520: D1CC000C 04201D0C
	s_mov_b32 s15, 0x36a00000                                  // 000000006528: BE8F00FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[14:15]                     // 000000006530: D280000C 00001D0C
	s_mov_b32 s14, 0xd2f1a9fc                                  // 000000006538: BE8E00FF D2F1A9FC
	s_mov_b32 s15, 0x3f40624d                                  // 000000006540: BE8F00FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[14:15], v[12:13]                   // 000000006548: 7CCC180E
	s_mov_b64 s[14:15], 0                                      // 00000000654C: BE8E0180
	s_and_saveexec_b64 s[18:19], vcc                           // 000000006550: BE92206A
	s_cbranch_execz 13                                         // 000000006554: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1a8c>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000006558: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 00000000655C: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 000000006560: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 000000006564: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000006568: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 000000006570: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 000000006574: 32141414
	s_mov_b64 s[14:15], exec                                   // 000000006578: BE8E017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 00000000657C: 3816170C
	s_orn2_b64 s[34:35], s[10:11], exec                        // 000000006580: 8AA27E0A
	global_store_dword v[10:11], v1, off offset:256            // 000000006584: DC708100 007F010A
	s_or_b64 exec, exec, s[18:19]                              // 00000000658C: 87FE127E
	s_andn2_b64 s[10:11], s[10:11], exec                       // 000000006590: 898A7E0A
	s_and_b64 s[18:19], s[34:35], exec                         // 000000006594: 86927E22
	s_orn2_b64 s[14:15], s[14:15], exec                        // 000000006598: 8A8E7E0E
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 00000000659C: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 0000000065A0: 87FE107E
	v_add_co_u32_e32 v10, vcc, 0x60, v2                        // 0000000065A4: 321404FF 00000060
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 0000000065AC: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 0000000065B0: 7DD81402
	s_mov_b32 s18, 0                                           // 0000000065B4: BE920080
	s_and_saveexec_b64 s[16:17], vcc                           // 0000000065B8: BE90206A
	s_cbranch_execz 68                                         // 0000000065BC: BF880044 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1bd0>
	v_lshlrev_b32_e32 v1, 3, v0                                // 0000000065C0: 24020083
	v_add_u32_e32 v1, 0x1800, v1                               // 0000000065C4: 680202FF 00001800
	ds_read2_b64 v[10:13], v1 offset1:32                       // 0000000065CC: D8EE2000 0A000001
	s_mov_b32 s19, 0x3e700000                                  // 0000000065D4: BE9300FF 3E700000
	s_mov_b32 s12, 0xd2f1a9fc                                  // 0000000065DC: BE8C00FF D2F1A9FC
	s_mov_b32 s13, 0x3f40624d                                  // 0000000065E4: BE8D00FF 3F40624D
	s_mov_b64 s[34:35], -1                                     // 0000000065EC: BEA201C1
	s_waitcnt lgkmcnt(0)                                       // 0000000065F0: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 0000000065F4: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000065FC: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000006604: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 00000000660C: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006610: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000006618: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 000000006620: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006628: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 00000000662C: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000006634: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 00000000663C: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006644: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006648: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 000000006650: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 000000006658: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[18:19], v[8:9]             // 000000006660: D1CC000C 0420250C
	s_mov_b32 s19, 0x36a00000                                  // 000000006668: BE9300FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[18:19]                     // 000000006670: D280000C 0000250C
	v_cmp_ge_f64_e32 vcc, s[12:13], v[12:13]                   // 000000006678: 7CCC180C
	s_mov_b64 s[12:13], 0                                      // 00000000667C: BE8C0180
	s_and_saveexec_b64 s[18:19], vcc                           // 000000006680: BE92206A
	s_cbranch_execz 13                                         // 000000006684: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1bbc>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000006688: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 00000000668C: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 000000006690: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 000000006694: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000006698: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 0000000066A0: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 0000000066A4: 32141414
	s_mov_b64 s[12:13], exec                                   // 0000000066A8: BE8C017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 0000000066AC: 3816170C
	s_orn2_b64 s[34:35], s[10:11], exec                        // 0000000066B0: 8AA27E0A
	global_store_dword v[10:11], v1, off offset:384            // 0000000066B4: DC708180 007F010A
	s_or_b64 exec, exec, s[18:19]                              // 0000000066BC: 87FE127E
	s_andn2_b64 s[10:11], s[10:11], exec                       // 0000000066C0: 898A7E0A
	s_and_b64 s[18:19], s[34:35], exec                         // 0000000066C4: 86927E22
	s_orn2_b64 s[12:13], s[12:13], exec                        // 0000000066C8: 8A8C7E0C
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 0000000066CC: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 0000000066D0: 87FE107E
	v_add_co_u32_e32 v10, vcc, 0x80, v2                        // 0000000066D4: 321404FF 00000080
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 0000000066DC: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 0000000066E0: 7DD81402
	s_mov_b64 s[34:35], -1                                     // 0000000066E4: BEA201C1
	s_mov_b64 s[40:41], -1                                     // 0000000066E8: BEA801C1
	s_and_saveexec_b64 s[16:17], vcc                           // 0000000066EC: BE90206A
	s_cbranch_execz 69                                         // 0000000066F0: BF880045 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1d08>
	v_lshlrev_b32_e32 v1, 3, v0                                // 0000000066F4: 24020083
	v_add_u32_e32 v1, 0x2000, v1                               // 0000000066F8: 680202FF 00002000
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000006700: D8EE2000 0A000001
	s_mov_b32 s19, 0x3e700000                                  // 000000006708: BE9300FF 3E700000
	s_mov_b32 s18, 0                                           // 000000006710: BE920080
	s_mov_b64 s[42:43], -1                                     // 000000006714: BEAA01C1
	s_waitcnt lgkmcnt(0)                                       // 000000006718: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 00000000671C: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000006724: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 00000000672C: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006734: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006738: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000006740: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 000000006748: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006750: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006754: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 00000000675C: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 000000006764: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 00000000676C: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006770: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 000000006778: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 000000006780: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[18:19], v[8:9]             // 000000006788: D1CC000C 0420250C
	s_mov_b32 s19, 0x36a00000                                  // 000000006790: BE9300FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[18:19]                     // 000000006798: D280000C 0000250C
	s_mov_b32 s18, 0xd2f1a9fc                                  // 0000000067A0: BE9200FF D2F1A9FC
	s_mov_b32 s19, 0x3f40624d                                  // 0000000067A8: BE9300FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[18:19], v[12:13]                   // 0000000067B0: 7CCC1812
	s_mov_b64 s[18:19], 0                                      // 0000000067B4: BE920180
	s_and_saveexec_b64 s[38:39], vcc                           // 0000000067B8: BEA6206A
	s_cbranch_execz 13                                         // 0000000067BC: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1cf4>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 0000000067C0: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 0000000067C4: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 0000000067C8: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 0000000067CC: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 0000000067D0: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 0000000067D8: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 0000000067DC: 32141414
	s_mov_b64 s[18:19], exec                                   // 0000000067E0: BE92017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 0000000067E4: 3816170C
	s_orn2_b64 s[42:43], s[10:11], exec                        // 0000000067E8: 8AAA7E0A
	global_store_dword v[10:11], v1, off offset:512            // 0000000067EC: DC708200 007F010A
	s_or_b64 exec, exec, s[38:39]                              // 0000000067F4: 87FE267E
	s_orn2_b64 s[40:41], s[18:19], exec                        // 0000000067F8: 8AA87E12
	s_andn2_b64 s[10:11], s[10:11], exec                       // 0000000067FC: 898A7E0A
	s_and_b64 s[18:19], s[42:43], exec                         // 000000006800: 86927E2A
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 000000006804: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 000000006808: 87FE107E
	v_add_co_u32_e32 v10, vcc, 0xa0, v2                        // 00000000680C: 321404FF 000000A0
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 000000006814: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 000000006818: 7DD81402
	s_mov_b32 s18, 0                                           // 00000000681C: BE920080
	s_and_saveexec_b64 s[16:17], vcc                           // 000000006820: BE90206A
	s_cbranch_execz 68                                         // 000000006824: BF880044 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1e38>
	v_lshlrev_b32_e32 v1, 3, v0                                // 000000006828: 24020083
	v_add_u32_e32 v1, 0x2800, v1                               // 00000000682C: 680202FF 00002800
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000006834: D8EE2000 0A000001
	s_mov_b32 s19, 0x3e700000                                  // 00000000683C: BE9300FF 3E700000
	s_mov_b64 s[38:39], -1                                     // 000000006844: BEA601C1
	s_waitcnt lgkmcnt(0)                                       // 000000006848: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 00000000684C: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000006854: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 00000000685C: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006864: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006868: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000006870: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 000000006878: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006880: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006884: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 00000000688C: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 000000006894: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 00000000689C: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000068A0: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 0000000068A8: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 0000000068B0: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[18:19], v[8:9]             // 0000000068B8: D1CC000C 0420250C
	s_mov_b32 s19, 0x36a00000                                  // 0000000068C0: BE9300FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[18:19]                     // 0000000068C8: D280000C 0000250C
	s_mov_b32 s18, 0xd2f1a9fc                                  // 0000000068D0: BE9200FF D2F1A9FC
	s_mov_b32 s19, 0x3f40624d                                  // 0000000068D8: BE9300FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[18:19], v[12:13]                   // 0000000068E0: 7CCC1812
	s_mov_b64 s[18:19], 0                                      // 0000000068E4: BE920180
	s_and_saveexec_b64 s[34:35], vcc                           // 0000000068E8: BEA2206A
	s_cbranch_execz 13                                         // 0000000068EC: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1e24>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 0000000068F0: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 0000000068F4: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 0000000068F8: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 0000000068FC: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000006900: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 000000006908: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 00000000690C: 32141414
	s_mov_b64 s[18:19], exec                                   // 000000006910: BE92017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 000000006914: 3816170C
	s_orn2_b64 s[38:39], s[10:11], exec                        // 000000006918: 8AA67E0A
	global_store_dword v[10:11], v1, off offset:640            // 00000000691C: DC708280 007F010A
	s_or_b64 exec, exec, s[34:35]                              // 000000006924: 87FE227E
	s_orn2_b64 s[34:35], s[18:19], exec                        // 000000006928: 8AA27E12
	s_andn2_b64 s[10:11], s[10:11], exec                       // 00000000692C: 898A7E0A
	s_and_b64 s[18:19], s[38:39], exec                         // 000000006930: 86927E26
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 000000006934: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 000000006938: 87FE107E
	v_add_co_u32_e32 v10, vcc, 0xc0, v2                        // 00000000693C: 321404FF 000000C0
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 000000006944: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 000000006948: 7DD81402
	s_mov_b64 s[44:45], -1                                     // 00000000694C: BEAC01C1
	s_mov_b64 s[46:47], -1                                     // 000000006950: BEAE01C1
	s_and_saveexec_b64 s[16:17], vcc                           // 000000006954: BE90206A
	s_cbranch_execz 69                                         // 000000006958: BF880045 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1f70>
	v_lshlrev_b32_e32 v1, 3, v0                                // 00000000695C: 24020083
	v_add_u32_e32 v1, 0x3000, v1                               // 000000006960: 680202FF 00003000
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000006968: D8EE2000 0A000001
	s_mov_b32 s19, 0x3e700000                                  // 000000006970: BE9300FF 3E700000
	s_mov_b32 s18, 0                                           // 000000006978: BE920080
	s_mov_b64 s[42:43], -1                                     // 00000000697C: BEAA01C1
	s_waitcnt lgkmcnt(0)                                       // 000000006980: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 000000006984: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 00000000698C: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000006994: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 00000000699C: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000069A0: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000069A8: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 0000000069B0: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000069B8: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000069BC: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 0000000069C4: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 0000000069CC: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 0000000069D4: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 0000000069D8: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 0000000069E0: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 0000000069E8: D1CC010C 0421E90A
	v_fma_f64 v[12:13], v[12:13], s[18:19], v[8:9]             // 0000000069F0: D1CC000C 0420250C
	s_mov_b32 s19, 0x36a00000                                  // 0000000069F8: BE9300FF 36A00000
	v_add_f64 v[12:13], v[12:13], s[18:19]                     // 000000006A00: D280000C 0000250C
	s_mov_b32 s18, 0xd2f1a9fc                                  // 000000006A08: BE9200FF D2F1A9FC
	s_mov_b32 s19, 0x3f40624d                                  // 000000006A10: BE9300FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[18:19], v[12:13]                   // 000000006A18: 7CCC1812
	s_mov_b64 s[18:19], 0                                      // 000000006A1C: BE920180
	s_and_saveexec_b64 s[38:39], vcc                           // 000000006A20: BEA6206A
	s_cbranch_execz 13                                         // 000000006A24: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x1f5c>
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000006A28: 7E021F0A
	v_mov_b32_e32 v11, s33                                     // 000000006A2C: 7E160221
	v_add_co_u32_e32 v10, vcc, s48, v2                         // 000000006A30: 32140430
	v_addc_co_u32_e32 v11, vcc, v3, v11, vcc                   // 000000006A34: 38161703
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 000000006A38: D28F000A 00021482
	v_mov_b32_e32 v12, s21                                     // 000000006A40: 7E180215
	v_add_co_u32_e32 v10, vcc, s20, v10                        // 000000006A44: 32141414
	s_mov_b64 s[18:19], exec                                   // 000000006A48: BE92017E
	v_addc_co_u32_e32 v11, vcc, v12, v11, vcc                  // 000000006A4C: 3816170C
	s_orn2_b64 s[42:43], s[10:11], exec                        // 000000006A50: 8AAA7E0A
	global_store_dword v[10:11], v1, off offset:768            // 000000006A54: DC708300 007F010A
	s_or_b64 exec, exec, s[38:39]                              // 000000006A5C: 87FE267E
	s_orn2_b64 s[46:47], s[18:19], exec                        // 000000006A60: 8AAE7E12
	s_andn2_b64 s[10:11], s[10:11], exec                       // 000000006A64: 898A7E0A
	s_and_b64 s[18:19], s[42:43], exec                         // 000000006A68: 86927E2A
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 000000006A6C: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 000000006A70: 87FE107E
	v_add_co_u32_e32 v10, vcc, 0xe0, v2                        // 000000006A74: 321404FF 000000E0
	v_addc_co_u32_e32 v11, vcc, 0, v3, vcc                     // 000000006A7C: 38160680
	v_cmp_gt_u64_e32 vcc, s[2:3], v[10:11]                     // 000000006A80: 7DD81402
	s_mov_b32 s18, 0                                           // 000000006A84: BE920080
	s_and_saveexec_b64 s[16:17], vcc                           // 000000006A88: BE90206A
	s_cbranch_execz 68                                         // 000000006A8C: BF880044 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x20a0>
	v_lshlrev_b32_e32 v1, 3, v0                                // 000000006A90: 24020083
	v_add_u32_e32 v1, 0x3800, v1                               // 000000006A94: 680202FF 00003800
	ds_read2_b64 v[10:13], v1 offset1:32                       // 000000006A9C: D8EE2000 0A000001
	s_mov_b32 s19, 0x3e700000                                  // 000000006AA4: BE9300FF 3E700000
	s_mov_b64 s[42:43], -1                                     // 000000006AAC: BEAA01C1
	s_waitcnt lgkmcnt(0)                                       // 000000006AB0: BF8CC07F
	v_add_f64 v[10:11], v[10:11], 0                            // 000000006AB4: D280000A 0001010A
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000006ABC: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:64 offset1:96            // 000000006AC4: D8EE6040 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006ACC: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006AD0: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000006AD8: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:128 offset1:160          // 000000006AE0: D8EEA080 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006AE8: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006AEC: D280000A 0002150E
	v_add_f64 v[14:15], v[10:11], v[12:13]                     // 000000006AF4: D280000E 0002190A
	ds_read2_b64 v[10:13], v1 offset0:192 offset1:224          // 000000006AFC: D8EEE0C0 0A000001
	s_waitcnt lgkmcnt(0)                                       // 000000006B04: BF8CC07F
	v_add_f64 v[10:11], v[14:15], v[10:11]                     // 000000006B08: D280000A 0002150E
	v_add_f64 v[10:11], v[10:11], v[12:13]                     // 000000006B10: D280000A 0002190A
	v_fma_f64 v[12:13], |v[10:11]|, 2.0, v[8:9]                // 000000006B18: D1CC010C 0421E90A
	v_fma_f64 v[8:9], v[12:13], s[18:19], v[8:9]               // 000000006B20: D1CC0008 0420250C
	s_mov_b32 s19, 0x36a00000                                  // 000000006B28: BE9300FF 36A00000
	v_add_f64 v[8:9], v[8:9], s[18:19]                         // 000000006B30: D2800008 00002508
	s_mov_b32 s18, 0xd2f1a9fc                                  // 000000006B38: BE9200FF D2F1A9FC
	s_mov_b32 s19, 0x3f40624d                                  // 000000006B40: BE9300FF 3F40624D
	v_cmp_ge_f64_e32 vcc, s[18:19], v[8:9]                     // 000000006B48: 7CCC1012
	s_mov_b64 s[18:19], 0                                      // 000000006B4C: BE920180
	s_and_saveexec_b64 s[38:39], vcc                           // 000000006B50: BEA6206A
	s_cbranch_execz 13                                         // 000000006B54: BF88000D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x208c>
	v_mov_b32_e32 v9, s33                                      // 000000006B58: 7E120221
	v_add_co_u32_e32 v8, vcc, s48, v2                          // 000000006B5C: 32100430
	v_addc_co_u32_e32 v9, vcc, v3, v9, vcc                     // 000000006B60: 38121303
	v_cvt_f32_f64_e32 v1, v[10:11]                             // 000000006B64: 7E021F0A
	v_lshlrev_b64 v[8:9], 2, v[8:9]                            // 000000006B68: D28F0008 00021082
	v_mov_b32_e32 v10, s21                                     // 000000006B70: 7E140215
	v_add_co_u32_e32 v8, vcc, s20, v8                          // 000000006B74: 32101014
	s_mov_b64 s[18:19], exec                                   // 000000006B78: BE92017E
	v_addc_co_u32_e32 v9, vcc, v10, v9, vcc                    // 000000006B7C: 3812130A
	s_orn2_b64 s[42:43], s[10:11], exec                        // 000000006B80: 8AAA7E0A
	global_store_dword v[8:9], v1, off offset:896              // 000000006B84: DC708380 007F0108
	s_or_b64 exec, exec, s[38:39]                              // 000000006B8C: 87FE267E
	s_orn2_b64 s[44:45], s[18:19], exec                        // 000000006B90: 8AAC7E12
	s_andn2_b64 s[10:11], s[10:11], exec                       // 000000006B94: 898A7E0A
	s_and_b64 s[18:19], s[42:43], exec                         // 000000006B98: 86927E2A
	s_or_b64 s[10:11], s[10:11], s[18:19]                      // 000000006B9C: 878A120A
	s_or_b64 exec, exec, s[16:17]                              // 000000006BA0: 87FE107E
	s_mov_b64 s[18:19], s[30:31]                               // 000000006BA4: BE92011E
	s_and_saveexec_b64 s[16:17], s[10:11]                      // 000000006BA8: BE90200A
	s_cbranch_execz 245                                        // 000000006BAC: BF8800F5 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2484>
	v_mov_b32_e32 v10, 0                                       // 000000006BB0: 7E140280
	v_mov_b32_e32 v11, 0                                       // 000000006BB4: 7E160280
	s_xor_b64 s[42:43], s[8:9], -1                             // 000000006BB8: 88AAC108
	s_xor_b64 s[38:39], s[6:7], -1                             // 000000006BBC: 88A6C106
	s_xor_b64 s[18:19], s[14:15], -1                           // 000000006BC0: 8892C10E
	s_xor_b64 s[14:15], s[12:13], -1                           // 000000006BC4: 888EC10C
	s_xor_b64 s[12:13], s[40:41], -1                           // 000000006BC8: 888CC128
	s_xor_b64 s[10:11], s[34:35], -1                           // 000000006BCC: 888AC122
	s_xor_b64 s[8:9], s[46:47], -1                             // 000000006BD0: 8888C12E
	s_xor_b64 s[6:7], s[44:45], -1                             // 000000006BD4: 8886C12C
	v_mov_b32_e32 v8, v10                                      // 000000006BD8: 7E10030A
	v_mov_b32_e32 v13, v11                                     // 000000006BDC: 7E1A030B
	v_mov_b32_e32 v15, v11                                     // 000000006BE0: 7E1E030B
	v_mov_b32_e32 v17, v11                                     // 000000006BE4: 7E22030B
	v_mov_b32_e32 v19, v11                                     // 000000006BE8: 7E26030B
	v_mov_b32_e32 v21, v11                                     // 000000006BEC: 7E2A030B
	v_mov_b32_e32 v23, v11                                     // 000000006BF0: 7E2E030B
	s_cmp_lt_i32 s22, 1                                        // 000000006BF4: BF048116
	v_mov_b32_e32 v9, v11                                      // 000000006BF8: 7E12030B
	v_mov_b32_e32 v12, v10                                     // 000000006BFC: 7E18030A
	v_mov_b32_e32 v14, v10                                     // 000000006C00: 7E1C030A
	v_mov_b32_e32 v16, v10                                     // 000000006C04: 7E20030A
	v_mov_b32_e32 v18, v10                                     // 000000006C08: 7E24030A
	v_mov_b32_e32 v20, v10                                     // 000000006C0C: 7E28030A
	v_mov_b32_e32 v22, v10                                     // 000000006C10: 7E2C030A
	s_cbranch_scc1 175                                         // 000000006C14: BF8500AF <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x23d4>
	s_ashr_i32 s37, s36, 31                                    // 000000006C18: 90259F24
	s_add_i32 s3, s36, s22                                     // 000000006C1C: 81031624
	s_lshl_b64 s[40:41], s[36:37], 2                           // 000000006C20: 8EA88224
	s_add_u32 s34, s24, s40                                    // 000000006C24: 80222818
	s_addc_u32 s35, s25, s41                                   // 000000006C28: 82232919
	v_mov_b32_e32 v22, 0                                       // 000000006C2C: 7E2C0280
	s_add_u32 s40, s26, s40                                    // 000000006C30: 8028281A
	v_mov_b32_e32 v23, 0                                       // 000000006C34: 7E2E0280
	v_mov_b32_e32 v20, v22                                     // 000000006C38: 7E280316
	v_mov_b32_e32 v18, v22                                     // 000000006C3C: 7E240316
	v_mov_b32_e32 v16, v22                                     // 000000006C40: 7E200316
	v_mov_b32_e32 v14, v22                                     // 000000006C44: 7E1C0316
	v_mov_b32_e32 v12, v22                                     // 000000006C48: 7E180316
	v_mov_b32_e32 v8, v22                                      // 000000006C4C: 7E100316
	v_mov_b32_e32 v10, v22                                     // 000000006C50: 7E140316
	s_addc_u32 s41, s27, s41                                   // 000000006C54: 8229291B
	v_mov_b32_e32 v21, v23                                     // 000000006C58: 7E2A0317
	v_mov_b32_e32 v19, v23                                     // 000000006C5C: 7E260317
	v_mov_b32_e32 v17, v23                                     // 000000006C60: 7E220317
	v_mov_b32_e32 v15, v23                                     // 000000006C64: 7E1E0317
	v_mov_b32_e32 v13, v23                                     // 000000006C68: 7E1A0317
	v_mov_b32_e32 v9, v23                                      // 000000006C6C: 7E120317
	v_mov_b32_e32 v11, v23                                     // 000000006C70: 7E160317
	s_branch 8                                                 // 000000006C74: BF820008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2198>
	s_or_b64 exec, exec, s[44:45]                              // 000000006C78: 87FE2C7E
	s_add_i32 s36, s36, 1                                      // 000000006C7C: 81248124
	s_add_u32 s34, s34, 4                                      // 000000006C80: 80228422
	s_addc_u32 s35, s35, 0                                     // 000000006C84: 82238023
	s_add_u32 s40, s40, 4                                      // 000000006C88: 80288428
	s_addc_u32 s41, s41, 0                                     // 000000006C8C: 82298029
	s_cmp_ge_i32 s36, s3                                       // 000000006C90: BF030324
	s_cbranch_scc1 143                                         // 000000006C94: BF85008F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x23d4>
	s_load_dword s22, s[40:41], 0x0                            // 000000006C98: C0020594 00000000
	s_load_dword s37, s[34:35], 0x0                            // 000000006CA0: C0020951 00000000
	v_mov_b32_e32 v1, s2                                       // 000000006CA8: 7E020202
	s_waitcnt lgkmcnt(0)                                       // 000000006CAC: BF8CC07F
	v_cvt_f64_f32_e32 v[24:25], s22                            // 000000006CB0: 7E302016
	v_mad_i64_i32 v[26:27], s[44:45], s37, v1, v[2:3]          // 000000006CB4: D1E92C1A 040A0225
	s_and_saveexec_b64 s[44:45], s[42:43]                      // 000000006CBC: BEAC202A
	s_cbranch_execnz 22                                        // 000000006CC0: BF890016 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x221c>
	s_or_b64 exec, exec, s[44:45]                              // 000000006CC4: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[38:39]                      // 000000006CC8: BEAC2026
	s_cbranch_execnz 33                                        // 000000006CCC: BF890021 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2254>
	s_or_b64 exec, exec, s[44:45]                              // 000000006CD0: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[18:19]                      // 000000006CD4: BEAC2012
	s_cbranch_execnz 44                                        // 000000006CD8: BF89002C <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x228c>
	s_or_b64 exec, exec, s[44:45]                              // 000000006CDC: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[14:15]                      // 000000006CE0: BEAC200E
	s_cbranch_execnz 55                                        // 000000006CE4: BF890037 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x22c4>
	s_or_b64 exec, exec, s[44:45]                              // 000000006CE8: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[12:13]                      // 000000006CEC: BEAC200C
	s_cbranch_execnz 66                                        // 000000006CF0: BF890042 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x22fc>
	s_or_b64 exec, exec, s[44:45]                              // 000000006CF4: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[10:11]                      // 000000006CF8: BEAC200A
	s_cbranch_execnz 77                                        // 000000006CFC: BF89004D <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2334>
	s_or_b64 exec, exec, s[44:45]                              // 000000006D00: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[8:9]                        // 000000006D04: BEAC2008
	s_cbranch_execnz 88                                        // 000000006D08: BF890058 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x236c>
	s_or_b64 exec, exec, s[44:45]                              // 000000006D0C: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[6:7]                        // 000000006D10: BEAC2006
	s_cbranch_execz 65496                                      // 000000006D14: BF88FFD8 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2178>
	s_branch 98                                                // 000000006D18: BF820062 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x23a4>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 000000006D1C: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 000000006D24: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000006D28: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 000000006D2C: 383A3B01
	global_load_dword v1, v[28:29], off                        // 000000006D30: DC508000 017F001C
	s_waitcnt vmcnt(0)                                         // 000000006D38: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 000000006D3C: 7E382101
	v_fma_f64 v[22:23], v[24:25], v[28:29], v[22:23]           // 000000006D40: D1CC0016 045A3918
	s_or_b64 exec, exec, s[44:45]                              // 000000006D48: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[38:39]                      // 000000006D4C: BEAC2026
	s_cbranch_execz 65503                                      // 000000006D50: BF88FFDF <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x21d0>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 000000006D54: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 000000006D5C: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000006D60: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 000000006D64: 383A3B01
	global_load_dword v1, v[28:29], off offset:128             // 000000006D68: DC508080 017F001C
	s_waitcnt vmcnt(0)                                         // 000000006D70: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 000000006D74: 7E382101
	v_fma_f64 v[20:21], v[24:25], v[28:29], v[20:21]           // 000000006D78: D1CC0014 04523918
	s_or_b64 exec, exec, s[44:45]                              // 000000006D80: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[18:19]                      // 000000006D84: BEAC2012
	s_cbranch_execz 65492                                      // 000000006D88: BF88FFD4 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x21dc>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 000000006D8C: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 000000006D94: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000006D98: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 000000006D9C: 383A3B01
	global_load_dword v1, v[28:29], off offset:256             // 000000006DA0: DC508100 017F001C
	s_waitcnt vmcnt(0)                                         // 000000006DA8: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 000000006DAC: 7E382101
	v_fma_f64 v[18:19], v[24:25], v[28:29], v[18:19]           // 000000006DB0: D1CC0012 044A3918
	s_or_b64 exec, exec, s[44:45]                              // 000000006DB8: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[14:15]                      // 000000006DBC: BEAC200E
	s_cbranch_execz 65481                                      // 000000006DC0: BF88FFC9 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x21e8>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 000000006DC4: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 000000006DCC: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000006DD0: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 000000006DD4: 383A3B01
	global_load_dword v1, v[28:29], off offset:384             // 000000006DD8: DC508180 017F001C
	s_waitcnt vmcnt(0)                                         // 000000006DE0: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 000000006DE4: 7E382101
	v_fma_f64 v[16:17], v[24:25], v[28:29], v[16:17]           // 000000006DE8: D1CC0010 04423918
	s_or_b64 exec, exec, s[44:45]                              // 000000006DF0: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[12:13]                      // 000000006DF4: BEAC200C
	s_cbranch_execz 65470                                      // 000000006DF8: BF88FFBE <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x21f4>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 000000006DFC: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 000000006E04: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000006E08: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 000000006E0C: 383A3B01
	global_load_dword v1, v[28:29], off offset:512             // 000000006E10: DC508200 017F001C
	s_waitcnt vmcnt(0)                                         // 000000006E18: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 000000006E1C: 7E382101
	v_fma_f64 v[14:15], v[24:25], v[28:29], v[14:15]           // 000000006E20: D1CC000E 043A3918
	s_or_b64 exec, exec, s[44:45]                              // 000000006E28: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[10:11]                      // 000000006E2C: BEAC200A
	s_cbranch_execz 65459                                      // 000000006E30: BF88FFB3 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2200>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 000000006E34: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 000000006E3C: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000006E40: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 000000006E44: 383A3B01
	global_load_dword v1, v[28:29], off offset:640             // 000000006E48: DC508280 017F001C
	s_waitcnt vmcnt(0)                                         // 000000006E50: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 000000006E54: 7E382101
	v_fma_f64 v[12:13], v[24:25], v[28:29], v[12:13]           // 000000006E58: D1CC000C 04323918
	s_or_b64 exec, exec, s[44:45]                              // 000000006E60: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[8:9]                        // 000000006E64: BEAC2008
	s_cbranch_execz 65448                                      // 000000006E68: BF88FFA8 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x220c>
	v_lshlrev_b64 v[28:29], 2, v[26:27]                        // 000000006E6C: D28F001C 00023482
	v_mov_b32_e32 v1, s29                                      // 000000006E74: 7E02021D
	v_add_co_u32_e32 v28, vcc, s28, v28                        // 000000006E78: 3238381C
	v_addc_co_u32_e32 v29, vcc, v1, v29, vcc                   // 000000006E7C: 383A3B01
	global_load_dword v1, v[28:29], off offset:768             // 000000006E80: DC508300 017F001C
	s_waitcnt vmcnt(0)                                         // 000000006E88: BF8C0F70
	v_cvt_f64_f32_e32 v[28:29], v1                             // 000000006E8C: 7E382101
	v_fma_f64 v[8:9], v[24:25], v[28:29], v[8:9]               // 000000006E90: D1CC0008 04223918
	s_or_b64 exec, exec, s[44:45]                              // 000000006E98: 87FE2C7E
	s_and_saveexec_b64 s[44:45], s[6:7]                        // 000000006E9C: BEAC2006
	s_cbranch_execz 65397                                      // 000000006EA0: BF88FF75 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2178>
	v_lshlrev_b64 v[26:27], 2, v[26:27]                        // 000000006EA4: D28F001A 00023482
	v_mov_b32_e32 v1, s29                                      // 000000006EAC: 7E02021D
	v_add_co_u32_e32 v26, vcc, s28, v26                        // 000000006EB0: 3234341C
	v_addc_co_u32_e32 v27, vcc, v1, v27, vcc                   // 000000006EB4: 38363701
	global_load_dword v1, v[26:27], off offset:896             // 000000006EB8: DC508380 017F001A
	s_waitcnt vmcnt(0)                                         // 000000006EC0: BF8C0F70
	v_cvt_f64_f32_e32 v[26:27], v1                             // 000000006EC4: 7E342101
	v_fma_f64 v[10:11], v[24:25], v[26:27], v[10:11]           // 000000006EC8: D1CC000A 042A3518
	s_branch 65385                                             // 000000006ED0: BF82FF69 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2178>
	v_mov_b32_e32 v1, s33                                      // 000000006ED4: 7E020221
	v_add_co_u32_e32 v24, vcc, s48, v2                         // 000000006ED8: 32300430
	v_addc_co_u32_e32 v25, vcc, v1, v3, vcc                    // 000000006EDC: 38320701
	s_and_saveexec_b64 s[2:3], s[42:43]                        // 000000006EE0: BE82202A
	s_cbranch_execnz 487                                       // 000000006EE4: BF8901E7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b84>
	s_or_b64 exec, exec, s[2:3]                                // 000000006EE8: 87FE027E
	s_and_saveexec_b64 s[2:3], s[38:39]                        // 000000006EEC: BE822026
	s_cbranch_execnz 495                                       // 000000006EF0: BF8901EF <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2bb0>
	s_or_b64 exec, exec, s[2:3]                                // 000000006EF4: 87FE027E
	s_and_saveexec_b64 s[2:3], s[18:19]                        // 000000006EF8: BE822012
	s_cbranch_execnz 503                                       // 000000006EFC: BF8901F7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2bdc>
	s_or_b64 exec, exec, s[2:3]                                // 000000006F00: 87FE027E
	s_and_saveexec_b64 s[2:3], s[14:15]                        // 000000006F04: BE82200E
	s_cbranch_execnz 511                                       // 000000006F08: BF8901FF <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2c08>
	s_or_b64 exec, exec, s[2:3]                                // 000000006F0C: 87FE027E
	s_and_saveexec_b64 s[2:3], s[12:13]                        // 000000006F10: BE82200C
	s_cbranch_execnz 519                                       // 000000006F14: BF890207 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2c34>
	s_or_b64 exec, exec, s[2:3]                                // 000000006F18: 87FE027E
	s_and_saveexec_b64 s[2:3], s[10:11]                        // 000000006F1C: BE82200A
	s_cbranch_execnz 527                                       // 000000006F20: BF89020F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2c60>
	s_or_b64 exec, exec, s[2:3]                                // 000000006F24: 87FE027E
	s_and_saveexec_b64 s[2:3], s[8:9]                          // 000000006F28: BE822008
	s_cbranch_execz 8                                          // 000000006F2C: BF880008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2450>
	v_cvt_f32_f64_e32 v1, v[8:9]                               // 000000006F30: 7E021F08
	v_lshlrev_b64 v[8:9], 2, v[24:25]                          // 000000006F34: D28F0008 00023082
	v_mov_b32_e32 v12, s21                                     // 000000006F3C: 7E180215
	v_add_co_u32_e32 v8, vcc, s20, v8                          // 000000006F40: 32101014
	v_addc_co_u32_e32 v9, vcc, v12, v9, vcc                    // 000000006F44: 3812130C
	global_store_dword v[8:9], v1, off offset:768              // 000000006F48: DC708300 007F0108
	s_or_b64 exec, exec, s[2:3]                                // 000000006F50: 87FE027E
	s_mov_b64 s[2:3], s[30:31]                                 // 000000006F54: BE82011E
	s_and_saveexec_b64 s[8:9], s[6:7]                          // 000000006F58: BE882006
	s_xor_b64 s[6:7], exec, s[8:9]                             // 000000006F5C: 8886087E
	v_cvt_f32_f64_e32 v9, v[10:11]                             // 000000006F60: 7E121F0A
	v_add_co_u32_e32 v12, vcc, 0xe0, v24                       // 000000006F64: 321830FF 000000E0
	v_addc_co_u32_e32 v13, vcc, 0, v25, vcc                    // 000000006F6C: 381A3280
	s_or_b64 s[2:3], s[30:31], exec                            // 000000006F70: 87827E1E
	s_or_b64 exec, exec, s[6:7]                                // 000000006F74: 87FE067E
	s_andn2_b64 s[6:7], s[30:31], exec                         // 000000006F78: 89867E1E
	s_and_b64 s[2:3], s[2:3], exec                             // 000000006F7C: 86827E02
	s_or_b64 s[18:19], s[6:7], s[2:3]                          // 000000006F80: 87920206
	s_or_b64 exec, exec, s[16:17]                              // 000000006F84: 87FE107E
	s_andn2_b64 s[2:3], s[30:31], exec                         // 000000006F88: 89827E1E
	s_and_b64 s[6:7], s[18:19], exec                           // 000000006F8C: 86867E12
	s_or_b64 s[30:31], s[2:3], s[6:7]                          // 000000006F90: 879E0602
	s_or_b64 exec, exec, s[4:5]                                // 000000006F94: 87FE047E
	s_branch 430                                               // 000000006F98: BF8201AE <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b54>
	s_waitcnt vmcnt(0)                                         // 000000006F9C: BF8C0F70
	v_cmp_gt_i32_e32 vcc, v7, v6                               // 000000006FA0: 7D880D07
	v_mov_b32_e32 v9, 0                                        // 000000006FA4: 7E120280
	v_mov_b32_e32 v8, 0                                        // 000000006FA8: 7E100280
	v_mov_b32_e32 v14, 0                                       // 000000006FAC: 7E1C0280
	v_mov_b32_e32 v15, 0                                       // 000000006FB0: 7E1E0280
	v_mov_b32_e32 v16, 0                                       // 000000006FB4: 7E200280
	v_mov_b32_e32 v17, 0                                       // 000000006FB8: 7E220280
	v_mov_b32_e32 v18, 0                                       // 000000006FBC: 7E240280
	v_mov_b32_e32 v19, 0                                       // 000000006FC0: 7E260280
	s_and_saveexec_b64 s[18:19], vcc                           // 000000006FC4: BE92206A
	s_cbranch_execz 281                                        // 000000006FC8: BF880119 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2930>
	v_add_co_u32_e32 v8, vcc, 32, v2                           // 000000006FCC: 321004A0
	s_ashr_i32 s35, s23, 31                                    // 000000006FD0: 90239F17
	s_mov_b32 s34, s23                                         // 000000006FD4: BEA20017
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000006FD8: 38120680
	v_cmp_gt_u64_e64 s[4:5], s[34:35], v[8:9]                  // 000000006FDC: D0EC0004 00021022
	v_add_co_u32_e32 v8, vcc, 64, v2                           // 000000006FE4: 321004C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000006FE8: 38120680
	v_cmp_gt_u64_e64 s[6:7], s[34:35], v[8:9]                  // 000000006FEC: D0EC0006 00021022
	v_add_co_u32_e32 v8, vcc, 0x60, v2                         // 000000006FF4: 321004FF 00000060
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000006FFC: 38120680
	v_cmp_gt_u64_e64 s[8:9], s[34:35], v[8:9]                  // 000000007000: D0EC0008 00021022
	v_add_co_u32_e32 v8, vcc, 0x80, v2                         // 000000007008: 321004FF 00000080
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000007010: 38120680
	v_cmp_gt_u64_e64 s[10:11], s[34:35], v[8:9]                // 000000007014: D0EC000A 00021022
	v_add_co_u32_e32 v8, vcc, 0xa0, v2                         // 00000000701C: 321004FF 000000A0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000007024: 38120680
	v_cmp_gt_u64_e64 s[12:13], s[34:35], v[8:9]                // 000000007028: D0EC000C 00021022
	v_add_co_u32_e32 v8, vcc, 0xc0, v2                         // 000000007030: 321004FF 000000C0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 000000007038: 38120680
	v_cmp_gt_u64_e64 s[14:15], s[34:35], v[8:9]                // 00000000703C: D0EC000E 00021022
	v_add_co_u32_e32 v8, vcc, 0xe0, v2                         // 000000007044: 321004FF 000000E0
	v_addc_co_u32_e32 v9, vcc, 0, v3, vcc                      // 00000000704C: 38120680
	v_cmp_gt_u64_e64 s[2:3], s[34:35], v[2:3]                  // 000000007050: D0EC0002 00020422
	v_cmp_gt_u64_e32 vcc, s[34:35], v[8:9]                     // 000000007058: 7DD81022
	s_mov_b64 s[36:37], 0                                      // 00000000705C: BEA40180
	v_mov_b32_e32 v19, 0                                       // 000000007060: 7E260280
	v_mov_b32_e32 v18, 0                                       // 000000007064: 7E240280
	v_mov_b32_e32 v17, 0                                       // 000000007068: 7E220280
	v_mov_b32_e32 v16, 0                                       // 00000000706C: 7E200280
	v_mov_b32_e32 v15, 0                                       // 000000007070: 7E1E0280
	v_mov_b32_e32 v14, 0                                       // 000000007074: 7E1C0280
	v_mov_b32_e32 v8, 0                                        // 000000007078: 7E100280
	v_mov_b32_e32 v9, 0                                        // 00000000707C: 7E120280
	s_branch 8                                                 // 000000007080: BF820008 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x25a4>
	s_or_b64 exec, exec, s[40:41]                              // 000000007084: 87FE287E
	s_or_b64 exec, exec, s[38:39]                              // 000000007088: 87FE267E
	v_add_u32_e32 v6, v1, v6                                   // 00000000708C: 680C0D01
	v_cmp_ge_i32_e64 s[16:17], v6, v7                          // 000000007090: D0C60010 00020F06
	s_or_b64 s[36:37], s[16:17], s[36:37]                      // 000000007098: 87A42410
	s_andn2_b64 exec, exec, s[36:37]                           // 00000000709C: 89FE247E
	s_cbranch_execz 226                                        // 0000000070A0: BF8800E2 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x292c>
	v_sub_u32_e32 v10, v7, v6                                  // 0000000070A4: 6A140D07
	v_min_i32_e32 v1, 32, v10                                  // 0000000070A8: 180214A0
	v_cmp_lt_i32_e64 s[16:17], v0, v1                          // 0000000070AC: D0C10010 00020300
	s_waitcnt vmcnt(1)                                         // 0000000070B4: BF8C0F71
	v_mov_b32_e32 v12, 0                                       // 0000000070B8: 7E180280
	s_waitcnt vmcnt(0)                                         // 0000000070BC: BF8C0F70
	v_mov_b32_e32 v13, 0                                       // 0000000070C0: 7E1A0280
	s_and_saveexec_b64 s[38:39], s[16:17]                      // 0000000070C4: BEA62010
	s_cbranch_execz 18                                         // 0000000070C8: BF880012 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2614>
	v_add_u32_e32 v11, v6, v0                                  // 0000000070CC: 68160106
	v_ashrrev_i32_e32 v12, 31, v11                             // 0000000070D0: 2218169F
	v_lshlrev_b64 v[20:21], 2, v[11:12]                        // 0000000070D4: D28F0014 00021682
	v_mov_b32_e32 v12, s25                                     // 0000000070DC: 7E180219
	v_add_co_u32_e64 v11, s[16:17], s24, v20                   // 0000000070E0: D119100B 00022818
	v_addc_co_u32_e64 v12, s[16:17], v12, v21, s[16:17]        // 0000000070E8: D11C100C 00422B0C
	global_load_dword v12, v[11:12], off                       // 0000000070F0: DC508000 0C7F000B
	v_mov_b32_e32 v11, s27                                     // 0000000070F8: 7E16021B
	v_add_co_u32_e64 v20, s[16:17], s26, v20                   // 0000000070FC: D1191014 0002281A
	v_addc_co_u32_e64 v21, s[16:17], v11, v21, s[16:17]        // 000000007104: D11C1015 00422B0B
	global_load_dword v13, v[20:21], off                       // 00000000710C: DC508000 0D7F0014
	s_or_b64 exec, exec, s[38:39]                              // 000000007114: 87FE267E
	v_cmp_lt_i32_e64 s[16:17], 0, v10                          // 000000007118: D0C10010 00021480
	s_and_saveexec_b64 s[38:39], s[16:17]                      // 000000007120: BEA62010
	s_cbranch_execz 65496                                      // 000000007124: BF88FFD8 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2588>
	v_mbcnt_lo_u32_b32 v10, -1, 0                              // 000000007128: D28C000A 000100C1
	v_mbcnt_hi_u32_b32 v10, -1, v10                            // 000000007130: D28D000A 000214C1
	s_mov_b32 s22, 0                                           // 000000007138: BE960080
	v_and_b32_e32 v20, 32, v10                                 // 00000000713C: 262814A0
	v_max_i32_e32 v21, 1, v1                                   // 000000007140: 1A2A0281
	s_mov_b64 s[40:41], 0                                      // 000000007144: BEA80180
	s_branch 7                                                 // 000000007148: BF820007 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2668>
	s_or_b64 exec, exec, s[42:43]                              // 00000000714C: 87FE2A7E
	s_add_i32 s22, s22, 1                                      // 000000007150: 81168116
	v_cmp_eq_u32_e64 s[16:17], s22, v21                        // 000000007154: D0CA0010 00022A16
	s_or_b64 s[40:41], s[16:17], s[40:41]                      // 00000000715C: 87A82810
	s_andn2_b64 exec, exec, s[40:41]                           // 000000007160: 89FE287E
	s_cbranch_execz 65479                                      // 000000007164: BF88FFC7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2584>
	v_or_b32_e32 v10, s22, v20                                 // 000000007168: 28142816
	v_lshlrev_b32_e32 v10, 2, v10                              // 00000000716C: 24141482
	s_waitcnt vmcnt(1)                                         // 000000007170: BF8C0F71
	ds_bpermute_b32 v11, v10, v12                              // 000000007174: D87E0000 0B000C0A
	s_waitcnt vmcnt(0) lgkmcnt(1)                              // 00000000717C: BF8C0170
	ds_bpermute_b32 v22, v10, v13                              // 000000007180: D87E0000 16000D0A
	s_waitcnt lgkmcnt(1)                                       // 000000007188: BF8CC17F
	v_mad_i64_i32 v[10:11], s[16:17], v11, s34, 0              // 00000000718C: D1E9100A 0200450B
	s_and_saveexec_b64 s[42:43], s[2:3]                        // 000000007194: BEAA2002
	s_cbranch_execnz 22                                        // 000000007198: BF890016 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26f4>
	s_or_b64 exec, exec, s[42:43]                              // 00000000719C: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[4:5]                        // 0000000071A0: BEAA2004
	s_cbranch_execnz 37                                        // 0000000071A4: BF890025 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x273c>
	s_or_b64 exec, exec, s[42:43]                              // 0000000071A8: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[6:7]                        // 0000000071AC: BEAA2006
	s_cbranch_execnz 52                                        // 0000000071B0: BF890034 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2784>
	s_or_b64 exec, exec, s[42:43]                              // 0000000071B4: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[8:9]                        // 0000000071B8: BEAA2008
	s_cbranch_execnz 67                                        // 0000000071BC: BF890043 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x27cc>
	s_or_b64 exec, exec, s[42:43]                              // 0000000071C0: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[10:11]                      // 0000000071C4: BEAA200A
	s_cbranch_execnz 82                                        // 0000000071C8: BF890052 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2814>
	s_or_b64 exec, exec, s[42:43]                              // 0000000071CC: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[12:13]                      // 0000000071D0: BEAA200C
	s_cbranch_execnz 97                                        // 0000000071D4: BF890061 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x285c>
	s_or_b64 exec, exec, s[42:43]                              // 0000000071D8: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[14:15]                      // 0000000071DC: BEAA200E
	s_cbranch_execnz 112                                       // 0000000071E0: BF890070 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x28a4>
	s_or_b64 exec, exec, s[42:43]                              // 0000000071E4: 87FE2A7E
	s_and_saveexec_b64 s[42:43], vcc                           // 0000000071E8: BEAA206A
	s_cbranch_execz 65495                                      // 0000000071EC: BF88FFD7 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x264c>
	s_branch 126                                               // 0000000071F0: BF82007E <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x28ec>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 0000000071F4: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 0000000071FC: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 000000007204: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 00000000720C: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 000000007210: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 000000007218: D11C1018 00423119
	global_load_dword v23, v[23:24], off                       // 000000007220: DC508000 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000007228: BF8C0070
	v_fmac_f32_e32 v19, v23, v22                               // 00000000722C: 76262D17
	s_or_b64 exec, exec, s[42:43]                              // 000000007230: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[4:5]                        // 000000007234: BEAA2004
	s_cbranch_execz 65499                                      // 000000007238: BF88FFDB <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26a8>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 00000000723C: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 000000007244: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 00000000724C: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 000000007254: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 000000007258: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 000000007260: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:128            // 000000007268: DC508080 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000007270: BF8C0070
	v_fmac_f32_e32 v18, v23, v22                               // 000000007274: 76242D17
	s_or_b64 exec, exec, s[42:43]                              // 000000007278: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[6:7]                        // 00000000727C: BEAA2006
	s_cbranch_execz 65484                                      // 000000007280: BF88FFCC <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26b4>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 000000007284: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 00000000728C: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 000000007294: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 00000000729C: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 0000000072A0: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 0000000072A8: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:256            // 0000000072B0: DC508100 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000072B8: BF8C0070
	v_fmac_f32_e32 v17, v23, v22                               // 0000000072BC: 76222D17
	s_or_b64 exec, exec, s[42:43]                              // 0000000072C0: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[8:9]                        // 0000000072C4: BEAA2008
	s_cbranch_execz 65469                                      // 0000000072C8: BF88FFBD <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26c0>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 0000000072CC: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 0000000072D4: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 0000000072DC: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 0000000072E4: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 0000000072E8: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 0000000072F0: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:384            // 0000000072F8: DC508180 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000007300: BF8C0070
	v_fmac_f32_e32 v16, v23, v22                               // 000000007304: 76202D17
	s_or_b64 exec, exec, s[42:43]                              // 000000007308: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[10:11]                      // 00000000730C: BEAA200A
	s_cbranch_execz 65454                                      // 000000007310: BF88FFAE <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26cc>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 000000007314: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 00000000731C: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 000000007324: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 00000000732C: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 000000007330: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 000000007338: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:512            // 000000007340: DC508200 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000007348: BF8C0070
	v_fmac_f32_e32 v15, v23, v22                               // 00000000734C: 761E2D17
	s_or_b64 exec, exec, s[42:43]                              // 000000007350: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[12:13]                      // 000000007354: BEAA200C
	s_cbranch_execz 65439                                      // 000000007358: BF88FF9F <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26d8>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 00000000735C: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 000000007364: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 00000000736C: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 000000007374: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 000000007378: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 000000007380: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:640            // 000000007388: DC508280 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000007390: BF8C0070
	v_fmac_f32_e32 v14, v23, v22                               // 000000007394: 761C2D17
	s_or_b64 exec, exec, s[42:43]                              // 000000007398: 87FE2A7E
	s_and_saveexec_b64 s[42:43], s[14:15]                      // 00000000739C: BEAA200E
	s_cbranch_execz 65424                                      // 0000000073A0: BF88FF90 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x26e4>
	v_add_co_u32_e64 v23, s[16:17], v10, v2                    // 0000000073A4: D1191017 0002050A
	v_addc_co_u32_e64 v24, s[16:17], v11, v3, s[16:17]         // 0000000073AC: D11C1018 0042070B
	v_lshlrev_b64 v[23:24], 2, v[23:24]                        // 0000000073B4: D28F0017 00022E82
	v_mov_b32_e32 v25, s29                                     // 0000000073BC: 7E32021D
	v_add_co_u32_e64 v23, s[16:17], s28, v23                   // 0000000073C0: D1191017 00022E1C
	v_addc_co_u32_e64 v24, s[16:17], v25, v24, s[16:17]        // 0000000073C8: D11C1018 00423119
	global_load_dword v23, v[23:24], off offset:768            // 0000000073D0: DC508300 177F0017
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000073D8: BF8C0070
	v_fmac_f32_e32 v8, v23, v22                                // 0000000073DC: 76102D17
	s_or_b64 exec, exec, s[42:43]                              // 0000000073E0: 87FE2A7E
	s_and_saveexec_b64 s[42:43], vcc                           // 0000000073E4: BEAA206A
	s_cbranch_execz 65368                                      // 0000000073E8: BF88FF58 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x264c>
	v_add_co_u32_e64 v10, s[16:17], v10, v2                    // 0000000073EC: D119100A 0002050A
	v_addc_co_u32_e64 v11, s[16:17], v11, v3, s[16:17]         // 0000000073F4: D11C100B 0042070B
	v_lshlrev_b64 v[10:11], 2, v[10:11]                        // 0000000073FC: D28F000A 00021482
	v_mov_b32_e32 v23, s29                                     // 000000007404: 7E2E021D
	v_add_co_u32_e64 v10, s[16:17], s28, v10                   // 000000007408: D119100A 0002141C
	v_addc_co_u32_e64 v11, s[16:17], v23, v11, s[16:17]        // 000000007410: D11C100B 00421717
	global_load_dword v10, v[10:11], off offset:896            // 000000007418: DC508380 0A7F000A
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 000000007420: BF8C0070
	v_fmac_f32_e32 v9, v10, v22                                // 000000007424: 76122D0A
	s_branch 65352                                             // 000000007428: BF82FF48 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x264c>
	s_or_b64 exec, exec, s[36:37]                              // 00000000742C: 87FE247E
	s_or_b64 exec, exec, s[18:19]                              // 000000007430: 87FE127E
	s_and_saveexec_b64 s[2:3], s[0:1]                          // 000000007434: BE822000
	s_cbranch_execz 133                                        // 000000007438: BF880085 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b50>
	s_ashr_i32 s1, s23, 31                                     // 00000000743C: 90019F17
	v_mul_lo_u32 v5, v5, s23                                   // 000000007440: D2850005 00002F05
	v_mul_lo_u32 v6, v4, s1                                    // 000000007448: D2850006 00000304
	v_mad_u64_u32 v[0:1], s[4:5], v4, s23, 0                   // 000000007450: D1E80400 02002F04
	s_mov_b32 s0, s23                                          // 000000007458: BE800017
	v_cmp_gt_u64_e32 vcc, s[0:1], v[2:3]                       // 00000000745C: 7DD80400
	v_add3_u32 v4, v1, v6, v5                                  // 000000007460: D1FF0004 04160D01
	s_and_saveexec_b64 s[4:5], vcc                             // 000000007468: BE84206A
	s_cbranch_execz 9                                          // 00000000746C: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2994>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 000000007470: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 000000007474: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 000000007478: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 000000007480: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 000000007484: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 000000007488: 380C0D01
	global_store_dword v[5:6], v19, off                        // 00000000748C: DC708000 007F1305
	s_or_b64 exec, exec, s[4:5]                                // 000000007494: 87FE047E
	v_add_co_u32_e32 v5, vcc, 32, v2                           // 000000007498: 320A04A0
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 00000000749C: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 0000000074A0: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 0000000074A4: BE84206A
	s_cbranch_execz 9                                          // 0000000074A8: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x29d0>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 0000000074AC: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 0000000074B0: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 0000000074B4: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 0000000074BC: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 0000000074C0: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 0000000074C4: 380C0D01
	global_store_dword v[5:6], v18, off offset:128             // 0000000074C8: DC708080 007F1205
	s_or_b64 exec, exec, s[4:5]                                // 0000000074D0: 87FE047E
	v_add_co_u32_e32 v5, vcc, 64, v2                           // 0000000074D4: 320A04C0
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 0000000074D8: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 0000000074DC: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 0000000074E0: BE84206A
	s_cbranch_execz 9                                          // 0000000074E4: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2a0c>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 0000000074E8: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 0000000074EC: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 0000000074F0: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 0000000074F8: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 0000000074FC: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 000000007500: 380C0D01
	global_store_dword v[5:6], v17, off offset:256             // 000000007504: DC708100 007F1105
	s_or_b64 exec, exec, s[4:5]                                // 00000000750C: 87FE047E
	v_add_co_u32_e32 v5, vcc, 0x60, v2                         // 000000007510: 320A04FF 00000060
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 000000007518: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 00000000751C: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 000000007520: BE84206A
	s_cbranch_execz 9                                          // 000000007524: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2a4c>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 000000007528: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 00000000752C: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 000000007530: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 000000007538: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 00000000753C: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 000000007540: 380C0D01
	global_store_dword v[5:6], v16, off offset:384             // 000000007544: DC708180 007F1005
	s_or_b64 exec, exec, s[4:5]                                // 00000000754C: 87FE047E
	v_add_co_u32_e32 v5, vcc, 0x80, v2                         // 000000007550: 320A04FF 00000080
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 000000007558: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 00000000755C: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 000000007560: BE84206A
	s_cbranch_execz 9                                          // 000000007564: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2a8c>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 000000007568: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 00000000756C: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 000000007570: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 000000007578: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 00000000757C: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 000000007580: 380C0D01
	global_store_dword v[5:6], v15, off offset:512             // 000000007584: DC708200 007F0F05
	s_or_b64 exec, exec, s[4:5]                                // 00000000758C: 87FE047E
	v_add_co_u32_e32 v5, vcc, 0xa0, v2                         // 000000007590: 320A04FF 000000A0
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 000000007598: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 00000000759C: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 0000000075A0: BE84206A
	s_cbranch_execz 9                                          // 0000000075A4: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2acc>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 0000000075A8: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 0000000075AC: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 0000000075B0: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 0000000075B8: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 0000000075BC: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 0000000075C0: 380C0D01
	global_store_dword v[5:6], v14, off offset:640             // 0000000075C4: DC708280 007F0E05
	s_or_b64 exec, exec, s[4:5]                                // 0000000075CC: 87FE047E
	v_add_co_u32_e32 v5, vcc, 0xc0, v2                         // 0000000075D0: 320A04FF 000000C0
	v_addc_co_u32_e32 v6, vcc, 0, v3, vcc                      // 0000000075D8: 380C0680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[5:6]                       // 0000000075DC: 7DD80A00
	s_and_saveexec_b64 s[4:5], vcc                             // 0000000075E0: BE84206A
	s_cbranch_execz 9                                          // 0000000075E4: BF880009 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b0c>
	v_add_co_u32_e32 v5, vcc, v0, v2                           // 0000000075E8: 320A0500
	v_addc_co_u32_e32 v6, vcc, v4, v3, vcc                     // 0000000075EC: 380C0704
	v_lshlrev_b64 v[5:6], 2, v[5:6]                            // 0000000075F0: D28F0005 00020A82
	v_mov_b32_e32 v1, s21                                      // 0000000075F8: 7E020215
	v_add_co_u32_e32 v5, vcc, s20, v5                          // 0000000075FC: 320A0A14
	v_addc_co_u32_e32 v6, vcc, v1, v6, vcc                     // 000000007600: 380C0D01
	global_store_dword v[5:6], v8, off offset:768              // 000000007604: DC708300 007F0805
	s_or_b64 exec, exec, s[4:5]                                // 00000000760C: 87FE047E
	v_add_co_u32_e32 v1, vcc, 0xe0, v2                         // 000000007610: 320204FF 000000E0
	v_addc_co_u32_e32 v2, vcc, 0, v3, vcc                      // 000000007618: 38040680
	v_cmp_gt_u64_e32 vcc, s[0:1], v[1:2]                       // 00000000761C: 7DD80200
	s_mov_b64 s[0:1], s[30:31]                                 // 000000007620: BE80011E
	s_and_saveexec_b64 s[4:5], vcc                             // 000000007624: BE84206A
	s_cbranch_execz 5                                          // 000000007628: BF880005 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b40>
	s_waitcnt vmcnt(1)                                         // 00000000762C: BF8C0F71
	v_add_co_u32_e32 v12, vcc, v0, v1                          // 000000007630: 32180300
	s_waitcnt vmcnt(0)                                         // 000000007634: BF8C0F70
	v_addc_co_u32_e32 v13, vcc, v4, v2, vcc                    // 000000007638: 381A0504
	s_or_b64 s[0:1], s[30:31], exec                            // 00000000763C: 87807E1E
	s_or_b64 exec, exec, s[4:5]                                // 000000007640: 87FE047E
	s_andn2_b64 s[4:5], s[30:31], exec                         // 000000007644: 89847E1E
	s_and_b64 s[0:1], s[0:1], exec                             // 000000007648: 86807E00
	s_or_b64 s[30:31], s[4:5], s[0:1]                          // 00000000764C: 879E0004
	s_or_b64 exec, exec, s[2:3]                                // 000000007650: 87FE027E
	s_and_saveexec_b64 s[0:1], s[30:31]                        // 000000007654: BE80201E
	s_cbranch_execnz 1                                         // 000000007658: BF890001 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2b60>
	s_endpgm                                                   // 00000000765C: BF810000
	s_waitcnt vmcnt(0)                                         // 000000007660: BF8C0F70
	v_lshlrev_b64 v[0:1], 2, v[12:13]                          // 000000007664: D28F0000 00021882
	v_mov_b32_e32 v2, s21                                      // 00000000766C: 7E040215
	v_add_co_u32_e32 v0, vcc, s20, v0                          // 000000007670: 32000014
	v_addc_co_u32_e32 v1, vcc, v2, v1, vcc                     // 000000007674: 38020302
	global_store_dword v[0:1], v9, off                         // 000000007678: DC708000 007F0900
	s_endpgm                                                   // 000000007680: BF810000
	v_cvt_f32_f64_e32 v1, v[22:23]                             // 000000007684: 7E021F16
	v_lshlrev_b64 v[22:23], 2, v[24:25]                        // 000000007688: D28F0016 00023082
	v_mov_b32_e32 v26, s21                                     // 000000007690: 7E340215
	v_add_co_u32_e32 v22, vcc, s20, v22                        // 000000007694: 322C2C14
	v_addc_co_u32_e32 v23, vcc, v26, v23, vcc                  // 000000007698: 382E2F1A
	global_store_dword v[22:23], v1, off                       // 00000000769C: DC708000 007F0116
	s_or_b64 exec, exec, s[2:3]                                // 0000000076A4: 87FE027E
	s_and_saveexec_b64 s[2:3], s[38:39]                        // 0000000076A8: BE822026
	s_cbranch_execz 65041                                      // 0000000076AC: BF88FE11 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x23f4>
	v_cvt_f32_f64_e32 v1, v[20:21]                             // 0000000076B0: 7E021F14
	v_lshlrev_b64 v[20:21], 2, v[24:25]                        // 0000000076B4: D28F0014 00023082
	v_mov_b32_e32 v22, s21                                     // 0000000076BC: 7E2C0215
	v_add_co_u32_e32 v20, vcc, s20, v20                        // 0000000076C0: 32282814
	v_addc_co_u32_e32 v21, vcc, v22, v21, vcc                  // 0000000076C4: 382A2B16
	global_store_dword v[20:21], v1, off offset:128            // 0000000076C8: DC708080 007F0114
	s_or_b64 exec, exec, s[2:3]                                // 0000000076D0: 87FE027E
	s_and_saveexec_b64 s[2:3], s[18:19]                        // 0000000076D4: BE822012
	s_cbranch_execz 65033                                      // 0000000076D8: BF88FE09 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2400>
	v_cvt_f32_f64_e32 v1, v[18:19]                             // 0000000076DC: 7E021F12
	v_lshlrev_b64 v[18:19], 2, v[24:25]                        // 0000000076E0: D28F0012 00023082
	v_mov_b32_e32 v20, s21                                     // 0000000076E8: 7E280215
	v_add_co_u32_e32 v18, vcc, s20, v18                        // 0000000076EC: 32242414
	v_addc_co_u32_e32 v19, vcc, v20, v19, vcc                  // 0000000076F0: 38262714
	global_store_dword v[18:19], v1, off offset:256            // 0000000076F4: DC708100 007F0112
	s_or_b64 exec, exec, s[2:3]                                // 0000000076FC: 87FE027E
	s_and_saveexec_b64 s[2:3], s[14:15]                        // 000000007700: BE82200E
	s_cbranch_execz 65025                                      // 000000007704: BF88FE01 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x240c>
	v_cvt_f32_f64_e32 v1, v[16:17]                             // 000000007708: 7E021F10
	v_lshlrev_b64 v[16:17], 2, v[24:25]                        // 00000000770C: D28F0010 00023082
	v_mov_b32_e32 v18, s21                                     // 000000007714: 7E240215
	v_add_co_u32_e32 v16, vcc, s20, v16                        // 000000007718: 32202014
	v_addc_co_u32_e32 v17, vcc, v18, v17, vcc                  // 00000000771C: 38222312
	global_store_dword v[16:17], v1, off offset:384            // 000000007720: DC708180 007F0110
	s_or_b64 exec, exec, s[2:3]                                // 000000007728: 87FE027E
	s_and_saveexec_b64 s[2:3], s[12:13]                        // 00000000772C: BE82200C
	s_cbranch_execz 65017                                      // 000000007730: BF88FDF9 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2418>
	v_cvt_f32_f64_e32 v1, v[14:15]                             // 000000007734: 7E021F0E
	v_lshlrev_b64 v[14:15], 2, v[24:25]                        // 000000007738: D28F000E 00023082
	v_mov_b32_e32 v16, s21                                     // 000000007740: 7E200215
	v_add_co_u32_e32 v14, vcc, s20, v14                        // 000000007744: 321C1C14
	v_addc_co_u32_e32 v15, vcc, v16, v15, vcc                  // 000000007748: 381E1F10
	global_store_dword v[14:15], v1, off offset:512            // 00000000774C: DC708200 007F010E
	s_or_b64 exec, exec, s[2:3]                                // 000000007754: 87FE027E
	s_and_saveexec_b64 s[2:3], s[10:11]                        // 000000007758: BE82200A
	s_cbranch_execz 65009                                      // 00000000775C: BF88FDF1 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2424>
	v_cvt_f32_f64_e32 v1, v[12:13]                             // 000000007760: 7E021F0C
	v_lshlrev_b64 v[12:13], 2, v[24:25]                        // 000000007764: D28F000C 00023082
	v_mov_b32_e32 v14, s21                                     // 00000000776C: 7E1C0215
	v_add_co_u32_e32 v12, vcc, s20, v12                        // 000000007770: 32181814
	v_addc_co_u32_e32 v13, vcc, v14, v13, vcc                  // 000000007774: 381A1B0E
	global_store_dword v[12:13], v1, off offset:640            // 000000007778: DC708280 007F010C
	s_or_b64 exec, exec, s[2:3]                                // 000000007780: 87FE027E
	s_and_saveexec_b64 s[2:3], s[8:9]                          // 000000007784: BE822008
	s_cbranch_execnz 65001                                     // 000000007788: BF89FDE9 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2430>
	s_branch 65008                                             // 00000000778C: BF82FDF0 <_ZN14diag_variant_b12_GLOBAL__N_120csr_fp64_heavy_wide8ILi8EEEviiPKiS3_PKfS5_Pf+0x2450>
		...

0000000000007800 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf>:
	s_load_dwordx2 s[0:1], s[4:5], 0x0                         // 000000007800: C0060002 00000000
	s_mov_b32 s3, 0                                            // 000000007808: BE830080
	s_mov_b32 s2, s7                                           // 00000000780C: BE820007
	s_mov_b32 s7, s3                                           // 000000007810: BE870003
	s_lshl_b64 s[6:7], s[6:7], 3                               // 000000007814: 8E868306
	v_mov_b32_e32 v2, s7                                       // 000000007818: 7E040207
	v_add_co_u32_e32 v6, vcc, s6, v1                           // 00000000781C: 320C0206
	v_addc_co_u32_e32 v7, vcc, 0, v2, vcc                      // 000000007820: 380E0480
	s_waitcnt lgkmcnt(0)                                       // 000000007824: BF8CC07F
	s_ashr_i32 s7, s0, 31                                      // 000000007828: 90079F00
	s_mov_b32 s6, s0                                           // 00000000782C: BE860000
	v_cmp_gt_u64_e32 vcc, s[6:7], v[6:7]                       // 000000007830: 7DD80C06
	s_and_saveexec_b64 s[6:7], vcc                             // 000000007834: BE86206A
	s_cbranch_execz 353                                        // 000000007838: BF880161 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x5c0>
	s_load_dwordx2 s[12:13], s[4:5], 0x8                       // 00000000783C: C0060302 00000008
	s_load_dwordx2 s[10:11], s[4:5], 0x10                      // 000000007844: C0060282 00000010
	s_load_dwordx2 s[8:9], s[4:5], 0x18                        // 00000000784C: C0060202 00000018
	s_load_dwordx2 s[6:7], s[4:5], 0x20                        // 000000007854: C0060182 00000020
	v_lshlrev_b64 v[1:2], 2, v[6:7]                            // 00000000785C: D28F0001 00020C82
	s_waitcnt lgkmcnt(0)                                       // 000000007864: BF8CC07F
	v_mov_b32_e32 v3, s13                                      // 000000007868: 7E06020D
	v_add_co_u32_e32 v1, vcc, s12, v1                          // 00000000786C: 3202020C
	v_addc_co_u32_e32 v2, vcc, v3, v2, vcc                     // 000000007870: 38040503
	global_load_dwordx2 v[8:9], v[1:2], off                    // 000000007874: DC548000 087F0001
	s_lshl_b64 s[2:3], s[2:3], 6                               // 00000000787C: 8E828602
	v_mov_b32_e32 v1, s3                                       // 000000007880: 7E020203
	v_add_co_u32_e32 v4, vcc, s2, v0                           // 000000007884: 32080002
	v_addc_co_u32_e32 v5, vcc, 0, v1, vcc                      // 000000007888: 380A0280
	s_waitcnt vmcnt(0)                                         // 00000000788C: BF8C0F70
	v_sub_u32_e32 v0, v9, v8                                   // 000000007890: 6A001109
	v_cmp_gt_i32_e32 vcc, 4, v0                                // 000000007894: 7D880084
	s_and_saveexec_b64 s[12:13], vcc                           // 000000007898: BE8C206A
	s_xor_b64 s[12:13], exec, s[12:13]                         // 00000000789C: 888C0C7E
	s_ashr_i32 s3, s1, 31                                      // 0000000078A0: 90039F01
	s_mov_b32 s2, s1                                           // 0000000078A4: BE820001
	s_or_saveexec_b64 s[12:13], s[12:13]                       // 0000000078A8: BE8C210C
	s_load_dwordx2 s[4:5], s[4:5], 0x28                        // 0000000078AC: C0060102 00000028
	v_mov_b32_e32 v0, s2                                       // 0000000078B4: 7E000202
	v_mov_b32_e32 v21, 0                                       // 0000000078B8: 7E2A0280
	v_mov_b32_e32 v1, s3                                       // 0000000078BC: 7E020203
	v_mov_b32_e32 v20, 0                                       // 0000000078C0: 7E280280
	s_xor_b64 exec, exec, s[12:13]                             // 0000000078C4: 88FE0C7E
	s_cbranch_execz 185                                        // 0000000078C8: BF8800B9 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x3b0>
	s_ashr_i32 s15, s1, 31                                     // 0000000078CC: 900F9F01
	s_mov_b32 s14, s1                                          // 0000000078D0: BE8E0001
	v_add_co_u32_e64 v0, s[0:1], 32, v4                        // 0000000078D4: D1190000 000208A0
	v_addc_co_u32_e64 v1, s[0:1], 0, v5, s[0:1]                // 0000000078DC: D11C0001 00020A80
	v_cmp_gt_u64_e64 s[0:1], s[14:15], v[0:1]                  // 0000000078E4: D0EC0000 0002000E
	v_ashrrev_i32_e32 v1, 31, v8                               // 0000000078EC: 2202109F
	v_mov_b32_e32 v0, v8                                       // 0000000078F0: 7E000308
	v_cmp_gt_u64_e32 vcc, s[14:15], v[4:5]                     // 0000000078F4: 7DD8080E
	v_lshlrev_b64 v[10:11], 2, v[0:1]                          // 0000000078F8: D28F000A 00020082
	v_sub_u32_e32 v8, 0, v8                                    // 000000007900: 6A101080
	s_mov_b64 s[16:17], 0                                      // 000000007904: BE900180
	v_mov_b32_e32 v20, 0                                       // 000000007908: 7E280280
	s_mov_b64 s[18:19], s[8:9]                                 // 00000000790C: BE920108
	s_mov_b64 s[20:21], s[10:11]                               // 000000007910: BE94010A
	v_mov_b32_e32 v21, 0                                       // 000000007914: 7E2A0280
	s_branch 26                                                // 000000007918: BF82001A <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x184>
	s_or_b64 exec, exec, s[22:23]                              // 00000000791C: 87FE167E
	s_waitcnt vmcnt(0)                                         // 000000007920: BF8C0F70
	v_fma_f32 v12, v0, v22, v21                                // 000000007924: D1CB000C 04562D00
	v_fma_f32 v0, v0, v26, v20                                 // 00000000792C: D1CB0000 04523500
	s_add_u32 s20, s20, 16                                     // 000000007934: 80149014
	v_fmac_f32_e32 v12, v1, v24                                // 000000007938: 76183101
	v_fmac_f32_e32 v0, v1, v28                                 // 00000000793C: 76003901
	s_addc_u32 s21, s21, 0                                     // 000000007940: 82158015
	v_add_u32_e32 v8, -4, v8                                   // 000000007944: 681010C4
	v_fmac_f32_e32 v12, v2, v23                                // 000000007948: 76182F02
	v_fmac_f32_e32 v0, v2, v27                                 // 00000000794C: 76003702
	v_add_u32_e32 v1, v9, v8                                   // 000000007950: 68021109
	s_add_u32 s18, s18, 16                                     // 000000007954: 80129012
	v_fmac_f32_e32 v12, v3, v25                                // 000000007958: 76183303
	v_fmac_f32_e32 v0, v3, v29                                 // 00000000795C: 76003B03
	s_addc_u32 s19, s19, 0                                     // 000000007960: 82138013
	v_cmp_gt_i32_e64 s[2:3], 4, v1                             // 000000007964: D0C40002 00020284
	v_cndmask_b32_e32 v21, v21, v12, vcc                       // 00000000796C: 002A1915
	s_or_b64 s[16:17], s[2:3], s[16:17]                        // 000000007970: 87901002
	v_cndmask_b32_e64 v20, v20, v0, s[0:1]                     // 000000007974: D1000014 00020114
	s_andn2_b64 exec, exec, s[16:17]                           // 00000000797C: 89FE107E
	s_cbranch_execz 135                                        // 000000007980: BF880087 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x3a0>
	v_mov_b32_e32 v1, s21                                      // 000000007984: 7E020215
	v_add_co_u32_e64 v0, s[2:3], s20, v10                      // 000000007988: D1190200 00021414
	v_addc_co_u32_e64 v1, s[2:3], v1, v11, s[2:3]              // 000000007990: D11C0201 000A1701
	global_load_dwordx4 v[22:25], v[0:1], off                  // 000000007998: DC5C8000 167F0000
	v_mov_b32_e32 v1, s19                                      // 0000000079A0: 7E020213
	v_add_co_u32_e64 v0, s[2:3], s18, v10                      // 0000000079A4: D1190200 00021412
	v_addc_co_u32_e64 v1, s[2:3], v1, v11, s[2:3]              // 0000000079AC: D11C0201 000A1701
	global_load_dwordx4 v[0:3], v[0:1], off                    // 0000000079B4: DC5C8000 007F0000
	s_waitcnt vmcnt(1)                                         // 0000000079BC: BF8C0F71
	v_mad_i64_i32 v[18:19], s[2:3], v22, s14, 0                // 0000000079C0: D1E90212 02001D16
	v_mad_i64_i32 v[16:17], s[2:3], v23, s14, 0                // 0000000079C8: D1E90210 02001D17
	v_mad_i64_i32 v[14:15], s[2:3], v24, s14, 0                // 0000000079D0: D1E9020E 02001D18
	v_mad_i64_i32 v[12:13], s[2:3], v25, s14, 0                // 0000000079D8: D1E9020C 02001D19
	v_mov_b32_e32 v22, 0                                       // 0000000079E0: 7E2C0280
	v_mov_b32_e32 v24, 0                                       // 0000000079E4: 7E300280
	v_mov_b32_e32 v23, 0                                       // 0000000079E8: 7E2E0280
	v_mov_b32_e32 v25, 0                                       // 0000000079EC: 7E320280
	s_and_saveexec_b64 s[22:23], vcc                           // 0000000079F0: BE96206A
	s_cbranch_execz 49                                         // 0000000079F4: BF880031 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x2bc>
	v_add_co_u32_e64 v22, s[2:3], v4, v18                      // 0000000079F8: D1190216 00022504
	v_addc_co_u32_e64 v23, s[2:3], v5, v19, s[2:3]             // 000000007A00: D11C0217 000A2705
	v_lshlrev_b64 v[22:23], 2, v[22:23]                        // 000000007A08: D28F0016 00022C82
	v_mov_b32_e32 v24, s7                                      // 000000007A10: 7E300207
	v_add_co_u32_e64 v26, s[2:3], s6, v22                      // 000000007A14: D119021A 00022C06
	v_addc_co_u32_e64 v27, s[2:3], v24, v23, s[2:3]            // 000000007A1C: D11C021B 000A2F18
	v_add_co_u32_e64 v22, s[2:3], v4, v16                      // 000000007A24: D1190216 00022104
	v_addc_co_u32_e64 v23, s[2:3], v5, v17, s[2:3]             // 000000007A2C: D11C0217 000A2305
	v_lshlrev_b64 v[22:23], 2, v[22:23]                        // 000000007A34: D28F0016 00022C82
	v_add_co_u32_e64 v28, s[2:3], s6, v22                      // 000000007A3C: D119021C 00022C06
	v_addc_co_u32_e64 v29, s[2:3], v24, v23, s[2:3]            // 000000007A44: D11C021D 000A2F18
	v_add_co_u32_e64 v22, s[2:3], v4, v14                      // 000000007A4C: D1190216 00021D04
	v_addc_co_u32_e64 v23, s[2:3], v5, v15, s[2:3]             // 000000007A54: D11C0217 000A1F05
	v_lshlrev_b64 v[22:23], 2, v[22:23]                        // 000000007A5C: D28F0016 00022C82
	v_add_co_u32_e64 v30, s[2:3], s6, v22                      // 000000007A64: D119021E 00022C06
	v_addc_co_u32_e64 v31, s[2:3], v24, v23, s[2:3]            // 000000007A6C: D11C021F 000A2F18
	v_add_co_u32_e64 v22, s[2:3], v4, v12                      // 000000007A74: D1190216 00021904
	v_addc_co_u32_e64 v23, s[2:3], v5, v13, s[2:3]             // 000000007A7C: D11C0217 000A1B05
	v_lshlrev_b64 v[22:23], 2, v[22:23]                        // 000000007A84: D28F0016 00022C82
	v_add_co_u32_e64 v32, s[2:3], s6, v22                      // 000000007A8C: D1190220 00022C06
	v_addc_co_u32_e64 v33, s[2:3], v24, v23, s[2:3]            // 000000007A94: D11C0221 000A2F18
	global_load_dword v22, v[26:27], off                       // 000000007A9C: DC508000 167F001A
	global_load_dword v24, v[28:29], off                       // 000000007AA4: DC508000 187F001C
	global_load_dword v23, v[30:31], off                       // 000000007AAC: DC508000 177F001E
	global_load_dword v25, v[32:33], off                       // 000000007AB4: DC508000 197F0020
	s_or_b64 exec, exec, s[22:23]                              // 000000007ABC: 87FE167E
	v_mov_b32_e32 v26, 0                                       // 000000007AC0: 7E340280
	v_mov_b32_e32 v28, 0                                       // 000000007AC4: 7E380280
	v_mov_b32_e32 v27, 0                                       // 000000007AC8: 7E360280
	v_mov_b32_e32 v29, 0                                       // 000000007ACC: 7E3A0280
	s_and_saveexec_b64 s[22:23], s[0:1]                        // 000000007AD0: BE962000
	s_cbranch_execz 65425                                      // 000000007AD4: BF88FF91 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x11c>
	v_add_co_u32_e64 v18, s[2:3], v4, v18                      // 000000007AD8: D1190212 00022504
	v_addc_co_u32_e64 v19, s[2:3], v5, v19, s[2:3]             // 000000007AE0: D11C0213 000A2705
	v_lshlrev_b64 v[18:19], 2, v[18:19]                        // 000000007AE8: D28F0012 00022482
	v_mov_b32_e32 v26, s7                                      // 000000007AF0: 7E340207
	v_add_co_u32_e64 v18, s[2:3], s6, v18                      // 000000007AF4: D1190212 00022406
	v_addc_co_u32_e64 v19, s[2:3], v26, v19, s[2:3]            // 000000007AFC: D11C0213 000A271A
	v_add_co_u32_e64 v16, s[2:3], v4, v16                      // 000000007B04: D1190210 00022104
	v_addc_co_u32_e64 v17, s[2:3], v5, v17, s[2:3]             // 000000007B0C: D11C0211 000A2305
	v_lshlrev_b64 v[16:17], 2, v[16:17]                        // 000000007B14: D28F0010 00022082
	v_add_co_u32_e64 v16, s[2:3], s6, v16                      // 000000007B1C: D1190210 00022006
	v_addc_co_u32_e64 v17, s[2:3], v26, v17, s[2:3]            // 000000007B24: D11C0211 000A231A
	v_add_co_u32_e64 v14, s[2:3], v4, v14                      // 000000007B2C: D119020E 00021D04
	v_addc_co_u32_e64 v15, s[2:3], v5, v15, s[2:3]             // 000000007B34: D11C020F 000A1F05
	v_lshlrev_b64 v[14:15], 2, v[14:15]                        // 000000007B3C: D28F000E 00021C82
	v_add_co_u32_e64 v14, s[2:3], s6, v14                      // 000000007B44: D119020E 00021C06
	v_addc_co_u32_e64 v15, s[2:3], v26, v15, s[2:3]            // 000000007B4C: D11C020F 000A1F1A
	v_add_co_u32_e64 v12, s[2:3], v4, v12                      // 000000007B54: D119020C 00021904
	v_addc_co_u32_e64 v13, s[2:3], v5, v13, s[2:3]             // 000000007B5C: D11C020D 000A1B05
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000007B64: D28F000C 00021882
	v_add_co_u32_e64 v12, s[2:3], s6, v12                      // 000000007B6C: D119020C 00021806
	v_addc_co_u32_e64 v13, s[2:3], v26, v13, s[2:3]            // 000000007B74: D11C020D 000A1B1A
	global_load_dword v26, v[18:19], off offset:128            // 000000007B7C: DC508080 1A7F0012
	global_load_dword v28, v[16:17], off offset:128            // 000000007B84: DC508080 1C7F0010
	global_load_dword v27, v[14:15], off offset:128            // 000000007B8C: DC508080 1B7F000E
	global_load_dword v29, v[12:13], off offset:128            // 000000007B94: DC508080 1D7F000C
	s_branch 65375                                             // 000000007B9C: BF82FF5F <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x11c>
	s_or_b64 exec, exec, s[16:17]                              // 000000007BA0: 87FE107E
	v_mov_b32_e32 v0, s14                                      // 000000007BA4: 7E00020E
	v_sub_u32_e32 v8, 0, v8                                    // 000000007BA8: 6A101080
	v_mov_b32_e32 v1, s15                                      // 000000007BAC: 7E02020F
	s_or_b64 exec, exec, s[12:13]                              // 000000007BB0: 87FE0C7E
	v_cmp_lt_i32_e32 vcc, v8, v9                               // 000000007BB4: 7D821308
	s_and_saveexec_b64 s[12:13], vcc                           // 000000007BB8: BE8C206A
	s_cbranch_execz 90                                         // 000000007BBC: BF88005A <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x528>
	v_add_co_u32_e64 v2, s[0:1], 32, v4                        // 000000007BC0: D1190002 000208A0
	v_addc_co_u32_e64 v3, s[0:1], 0, v5, s[0:1]                // 000000007BC8: D11C0003 00020A80
	v_cmp_lt_u64_e64 s[0:1], v[2:3], v[0:1]                    // 000000007BD0: D0E90000 00020102
	v_ashrrev_i32_e32 v3, 31, v8                               // 000000007BD8: 2206109F
	v_mov_b32_e32 v2, v8                                       // 000000007BDC: 7E040308
	v_lshlrev_b64 v[10:11], 2, v[2:3]                          // 000000007BE0: D28F000A 00020482
	v_mov_b32_e32 v3, s11                                      // 000000007BE8: 7E06020B
	v_add_co_u32_e64 v2, s[2:3], s10, v10                      // 000000007BEC: D1190202 0002140A
	v_addc_co_u32_e64 v3, s[2:3], v3, v11, s[2:3]              // 000000007BF4: D11C0203 000A1703
	v_cmp_lt_u64_e32 vcc, v[4:5], v[0:1]                       // 000000007BFC: 7DD20104
	v_mov_b32_e32 v12, s9                                      // 000000007C00: 7E180209
	v_add_co_u32_e64 v10, s[2:3], s8, v10                      // 000000007C04: D119020A 00021408
	v_addc_co_u32_e64 v11, s[2:3], v12, v11, s[2:3]            // 000000007C0C: D11C020B 000A170C
	s_mov_b64 s[8:9], 0                                        // 000000007C14: BE880180
	s_branch 15                                                // 000000007C18: BF82000F <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x458>
	s_or_b64 exec, exec, s[10:11]                              // 000000007C1C: 87FE0A7E
	v_add_co_u32_e64 v2, s[2:3], 4, v2                         // 000000007C20: D1190202 00020484
	v_add_u32_e32 v8, 1, v8                                    // 000000007C28: 68101081
	v_addc_co_u32_e64 v3, s[2:3], 0, v3, s[2:3]                // 000000007C2C: D11C0203 000A0680
	v_cmp_ge_i32_e64 s[2:3], v8, v9                            // 000000007C34: D0C60002 00021308
	s_or_b64 s[8:9], s[2:3], s[8:9]                            // 000000007C3C: 87880802
	v_add_co_u32_e64 v10, s[2:3], 4, v10                       // 000000007C40: D119020A 00021484
	v_addc_co_u32_e64 v11, s[2:3], 0, v11, s[2:3]              // 000000007C48: D11C020B 000A1680
	s_andn2_b64 exec, exec, s[8:9]                             // 000000007C50: 89FE087E
	s_cbranch_execz 51                                         // 000000007C54: BF880033 <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x524>
	global_load_dword v12, v[2:3], off                         // 000000007C58: DC508000 0C7F0002
	s_waitcnt vmcnt(1)                                         // 000000007C60: BF8C0F71
	global_load_dword v14, v[10:11], off                       // 000000007C64: DC508000 0E7F000A
	s_waitcnt vmcnt(1)                                         // 000000007C6C: BF8C0F71
	v_ashrrev_i32_e32 v13, 31, v12                             // 000000007C70: 221A189F
	v_mul_lo_u32 v15, v12, v1                                  // 000000007C74: D285000F 0002030C
	v_mul_lo_u32 v16, v13, v0                                  // 000000007C7C: D2850010 0002010D
	v_mad_u64_u32 v[12:13], s[2:3], v12, v0, 0                 // 000000007C84: D1E8020C 0202010C
	v_add3_u32 v13, v13, v15, v16                              // 000000007C8C: D1FF000D 04421F0D
	s_and_saveexec_b64 s[10:11], vcc                           // 000000007C94: BE8A206A
	s_cbranch_execz 15                                         // 000000007C98: BF88000F <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x4d8>
	v_add_co_u32_e64 v15, s[2:3], v4, v12                      // 000000007C9C: D119020F 00021904
	v_addc_co_u32_e64 v16, s[2:3], v5, v13, s[2:3]             // 000000007CA4: D11C0210 000A1B05
	v_lshlrev_b64 v[15:16], 2, v[15:16]                        // 000000007CAC: D28F000F 00021E82
	v_mov_b32_e32 v17, s7                                      // 000000007CB4: 7E220207
	v_add_co_u32_e64 v15, s[2:3], s6, v15                      // 000000007CB8: D119020F 00021E06
	v_addc_co_u32_e64 v16, s[2:3], v17, v16, s[2:3]            // 000000007CC0: D11C0210 000A2111
	global_load_dword v15, v[15:16], off                       // 000000007CC8: DC508000 0F7F000F
	s_waitcnt vmcnt(0)                                         // 000000007CD0: BF8C0F70
	v_fmac_f32_e32 v21, v14, v15                               // 000000007CD4: 762A1F0E
	s_or_b64 exec, exec, s[10:11]                              // 000000007CD8: 87FE0A7E
	s_and_saveexec_b64 s[10:11], s[0:1]                        // 000000007CDC: BE8A2000
	s_cbranch_execz 65486                                      // 000000007CE0: BF88FFCE <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x41c>
	v_add_co_u32_e64 v12, s[2:3], v4, v12                      // 000000007CE4: D119020C 00021904
	v_addc_co_u32_e64 v13, s[2:3], v5, v13, s[2:3]             // 000000007CEC: D11C020D 000A1B05
	v_lshlrev_b64 v[12:13], 2, v[12:13]                        // 000000007CF4: D28F000C 00021882
	v_mov_b32_e32 v15, s7                                      // 000000007CFC: 7E1E0207
	v_add_co_u32_e64 v12, s[2:3], s6, v12                      // 000000007D00: D119020C 00021806
	v_addc_co_u32_e64 v13, s[2:3], v15, v13, s[2:3]            // 000000007D08: D11C020D 000A1B0F
	global_load_dword v12, v[12:13], off offset:128            // 000000007D10: DC508080 0C7F000C
	s_waitcnt vmcnt(0)                                         // 000000007D18: BF8C0F70
	v_fmac_f32_e32 v20, v14, v12                               // 000000007D1C: 7628190E
	s_branch 65470                                             // 000000007D20: BF82FFBE <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x41c>
	s_or_b64 exec, exec, s[8:9]                                // 000000007D24: 87FE087E
	s_or_b64 exec, exec, s[12:13]                              // 000000007D28: 87FE0C7E
	v_mul_lo_u32 v7, v7, v0                                    // 000000007D2C: D2850007 00020107
	v_mul_lo_u32 v8, v6, v1                                    // 000000007D34: D2850008 00020306
	v_mad_u64_u32 v[2:3], s[0:1], v6, v0, 0                    // 000000007D3C: D1E80002 02020106
	v_cmp_lt_u64_e32 vcc, v[4:5], v[0:1]                       // 000000007D44: 7DD20104
	v_add3_u32 v3, v3, v8, v7                                  // 000000007D48: D1FF0003 041E1103
	s_and_saveexec_b64 s[0:1], vcc                             // 000000007D50: BE80206A
	s_cbranch_execz 10                                         // 000000007D54: BF88000A <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x580>
	v_add_co_u32_e32 v6, vcc, v4, v2                           // 000000007D58: 320C0504
	v_addc_co_u32_e32 v7, vcc, v5, v3, vcc                     // 000000007D5C: 380E0705
	v_lshlrev_b64 v[6:7], 2, v[6:7]                            // 000000007D60: D28F0006 00020C82
	s_waitcnt lgkmcnt(0)                                       // 000000007D68: BF8CC07F
	v_mov_b32_e32 v8, s5                                       // 000000007D6C: 7E100205
	v_add_co_u32_e32 v6, vcc, s4, v6                           // 000000007D70: 320C0C04
	v_addc_co_u32_e32 v7, vcc, v8, v7, vcc                     // 000000007D74: 380E0F08
	global_store_dword v[6:7], v21, off                        // 000000007D78: DC708000 007F1506
	s_or_b64 exec, exec, s[0:1]                                // 000000007D80: 87FE007E
	v_add_co_u32_e32 v6, vcc, 32, v4                           // 000000007D84: 320C08A0
	v_addc_co_u32_e32 v7, vcc, 0, v5, vcc                      // 000000007D88: 380E0A80
	v_cmp_lt_u64_e32 vcc, v[6:7], v[0:1]                       // 000000007D8C: 7DD20106
	s_and_b64 exec, exec, vcc                                  // 000000007D90: 86FE6A7E
	s_cbranch_execz 10                                         // 000000007D94: BF88000A <_ZN14diag_variant_b12_GLOBAL__N_117csr_register_tileILi2EEEviiPKiS3_PKfS5_Pf+0x5c0>
	v_add_co_u32_e32 v0, vcc, v4, v2                           // 000000007D98: 32000504
	v_addc_co_u32_e32 v1, vcc, v5, v3, vcc                     // 000000007D9C: 38020705
	v_lshlrev_b64 v[0:1], 2, v[0:1]                            // 000000007DA0: D28F0000 00020082
	s_waitcnt lgkmcnt(0)                                       // 000000007DA8: BF8CC07F
	v_mov_b32_e32 v2, s5                                       // 000000007DAC: 7E040205
	v_add_co_u32_e32 v0, vcc, s4, v0                           // 000000007DB0: 32000004
	v_addc_co_u32_e32 v1, vcc, v2, v1, vcc                     // 000000007DB4: 38020302
	global_store_dword v[0:1], v20, off offset:128             // 000000007DB8: DC708080 007F1400
	s_endpgm                                                   // 000000007DC0: BF810000
