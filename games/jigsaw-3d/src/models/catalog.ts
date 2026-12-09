export interface PuzzleModelDefinition {
  id: string;
  displayName: string;
  subtitle: string;
  completeUrl: string;
  piecesUrl: string;
  pieceNamePrefix: string;
  expectedPieceCount: number;
  /** Material names whose emissive glow should remain untouched during piece highlighting. */
  preserveEmissiveMaterials: string[];
  ghostColor: number;
  /** World-space Y coordinate the camera should focus on for this figure. */
  cameraFocusY: number;
  /** Radial layout for scattering unused pieces around the central pedestal. */
  scatterInnerRadius: number;
  scatterOuterRadius: number;
  scatterInnerHeight: number;
  scatterOuterHeight: number;
  /** Optional inverted-hull outline thickness (0 = pure matte vinyl figurine finish). */
  outlineThickness: number;
}

export const CHRISTMAS_GINGERBREAD_HOUSE_MODEL: PuzzleModelDefinition = {
  id: 'christmas_gingerbread_house',
  displayName: 'クリスマス3Dパズル ～お菓子の家をつくろう！～',
  subtitle: '12個の立体ピースを組み合わせて、お菓子の家とツリーのフィギュアを完成させよう',
  completeUrl: 'assets/models/gingerbread_complete.glb',
  piecesUrl: 'assets/models/gingerbread_pieces.glb',
  pieceNamePrefix: 'Piece_',
  expectedPieceCount: 12,
  preserveEmissiveMaterials: [
    'WindowGlow',
    'TreeStarGlow',
    'TreeBulbRed',
    'TreeBulbGold',
    'TreeBulbBlue',
    'TreeBulbPink',
    'TreeBulbWarm',
  ],
  ghostColor: 0x1b6e44,
  cameraFocusY: 0.72,
  scatterInnerRadius: 2.05,
  scatterOuterRadius: 2.65,
  scatterInnerHeight: 0.36,
  scatterOuterHeight: 0.78,
  outlineThickness: 0,
};

export function getDefaultPuzzleModel(): PuzzleModelDefinition {
  return CHRISTMAS_GINGERBREAD_HOUSE_MODEL;
}
