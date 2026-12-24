// Private objective.rs addition. The class is valid only for the four
// immutable input marks read by Site::contact_flags in the pinned source.
use crate::topology::Site;

type Flags = (bool, bool, bool);
pub(crate) struct ContactRows(Vec<Vec<Flags>>);

impl ContactRows {
    #[inline]
    fn key(a: &Site) -> usize {
        a.hydrophobic as usize + 2 * a.aromatic as usize
            + 4 * a.donor as usize + 8 * a.acceptor as usize
    }

    pub(crate) fn prepare(ligand: &[Site], receptor: &[Site]) -> Self {
        if receptor.len() > 65_536 || receptor.is_empty() {
            return Self(Vec::new());
        }
        let mut rows = vec![Vec::new(); 16];
        for a in ligand {
            if a.kind == 0 { continue; }
            let row = &mut rows[Self::key(a)];
            if row.is_empty() {
                *row = receptor.iter().map(|b| a.contact_flags(b)).collect();
            }
        }
        Self(rows)
    }

    #[inline]
    fn row(&self, a: &Site) -> Option<&[Flags]> {
        self.0.get(Self::key(a)).map(Vec::as_slice)
    }
}
