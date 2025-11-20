# Third-Party Cubin Fixtures

The following test cubins under this directory were not produced in-house;
they are real `nvcc`-emitted artifacts redistributed from public MIT-licensed
upstream projects so that CI can verify our SASS grammar against ground-truth
cubins for compute capabilities we cannot easily compile for locally.

Each upstream's `LICENSE` text is reproduced below in full.

---

## `pascal_war_sm_60.cubin`

Source: [eric1hello/CuAssembler](https://github.com/eric1hello/CuAssembler) →
`TestData/CuTest2/dump.test_war.sm_60.cubin`

License: MIT — from `LICENCE.md` in that repository (identical to the
`cloudcores/CuAssembler` text below):

```
 The MIT License (MIT)

Copyright © 2019-2022 <copyright cloudcores>

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the “Software”), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

---

## `cudatest_sm_61.cubin`, `cudatest_sm_75.cubin`

Source: [cloudcores/CuAssembler](https://github.com/cloudcores/CuAssembler) →
`TestData/CuTest/cudatest.6.sm_61.cubin` and `cudatest.7.sm_75.cubin`

License: MIT — from `LICENCE.md`:

```
 The MIT License (MIT)

Copyright © 2019-2022 <copyright cloudcores>

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the “Software”), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

---

## `memcpy_sm_70.cubin`, `memcpy_sm_72.cubin`

Source: [mikex86/LibreCuda](https://github.com/mikex86/LibreCuda) →
`driverapi/kernels/memcpy/output/memcpy_sm_70.cubin` and `memcpy_sm_72.cubin`

License: MIT — from `LICENSE` in the repository root:

```
/*
* Copyright 2024 Michael Keiblinger
*
* Permission is hereby granted, free of charge, to any person obtaining
* a copy of this software and associated documentation files
* (the "Software"), to deal in the Software without restriction,
* including without limitation the rights to use, copy, modify, merge,
* publish, distribute, sublicense, and/or sell copies of the Software,
* and to permit persons to whom the Software is furnished to do so,
* subject to the following conditions:
*
* The above copyright notice and this permission notice shall be
* included in all copies or substantial portions of the Software.
*
* THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
* EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
* MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
* IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
* CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT,
* TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
* SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
*/
```
