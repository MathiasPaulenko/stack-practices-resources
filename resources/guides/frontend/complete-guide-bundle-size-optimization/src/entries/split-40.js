import { mount, currentRoute } from '../lib/shell.js';

mount('<p>Dashboard shell</p>');

if (currentRoute() === 'reports') {
  const [slice01, slice02, slice03, slice04, slice05, slice06, slice07, slice08, slice09, slice10, slice11, slice12, slice13, slice14, slice15, slice16, slice17, slice18, slice19, slice20, slice21, slice22, slice23, slice24, slice25, slice26, slice27, slice28, slice29, slice30, slice31, slice32, slice33, slice34, slice35, slice36, slice37, slice38, slice39, slice40] = await Promise.all([
    import('../report/slice-01.js'),
    import('../report/slice-02.js'),
    import('../report/slice-03.js'),
    import('../report/slice-04.js'),
    import('../report/slice-05.js'),
    import('../report/slice-06.js'),
    import('../report/slice-07.js'),
    import('../report/slice-08.js'),
    import('../report/slice-09.js'),
    import('../report/slice-10.js'),
    import('../report/slice-11.js'),
    import('../report/slice-12.js'),
    import('../report/slice-13.js'),
    import('../report/slice-14.js'),
    import('../report/slice-15.js'),
    import('../report/slice-16.js'),
    import('../report/slice-17.js'),
    import('../report/slice-18.js'),
    import('../report/slice-19.js'),
    import('../report/slice-20.js'),
    import('../report/slice-21.js'),
    import('../report/slice-22.js'),
    import('../report/slice-23.js'),
    import('../report/slice-24.js'),
    import('../report/slice-25.js'),
    import('../report/slice-26.js'),
    import('../report/slice-27.js'),
    import('../report/slice-28.js'),
    import('../report/slice-29.js'),
    import('../report/slice-30.js'),
    import('../report/slice-31.js'),
    import('../report/slice-32.js'),
    import('../report/slice-33.js'),
    import('../report/slice-34.js'),
    import('../report/slice-35.js'),
    import('../report/slice-36.js'),
    import('../report/slice-37.js'),
    import('../report/slice-38.js'),
    import('../report/slice-39.js'),
    import('../report/slice-40.js'),
  ]);
  mount([slice01.renderSlice01(), slice02.renderSlice02(), slice03.renderSlice03(), slice04.renderSlice04(), slice05.renderSlice05(), slice06.renderSlice06(), slice07.renderSlice07(), slice08.renderSlice08(), slice09.renderSlice09(), slice10.renderSlice10(), slice11.renderSlice11(), slice12.renderSlice12(), slice13.renderSlice13(), slice14.renderSlice14(), slice15.renderSlice15(), slice16.renderSlice16(), slice17.renderSlice17(), slice18.renderSlice18(), slice19.renderSlice19(), slice20.renderSlice20(), slice21.renderSlice21(), slice22.renderSlice22(), slice23.renderSlice23(), slice24.renderSlice24(), slice25.renderSlice25(), slice26.renderSlice26(), slice27.renderSlice27(), slice28.renderSlice28(), slice29.renderSlice29(), slice30.renderSlice30(), slice31.renderSlice31(), slice32.renderSlice32(), slice33.renderSlice33(), slice34.renderSlice34(), slice35.renderSlice35(), slice36.renderSlice36(), slice37.renderSlice37(), slice38.renderSlice38(), slice39.renderSlice39(), slice40.renderSlice40()].join(''));
}
