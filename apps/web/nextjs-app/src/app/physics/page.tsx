import Link from "next/link";

export default function PhysicsPage() {
  return (
    <div className="container mx-auto px-4 py-8 max-w-4xl">
      <h1 className="text-4xl font-bold mb-6">Physics and Scientific Methodology</h1>
      
      <p className="text-lg mb-8">
        Geophysics OS implements forward modeling and inversion for seven geophysical methods.
        All implementations are deterministic, versioned, and fully documented.
      </p>

      <div className="grid gap-6 md:grid-cols-2 mb-8">
        <div className="border rounded-lg p-6">
          <h2 className="text-2xl font-semibold mb-4">Reference-Grade</h2>
          <ul className="space-y-2">
            <li>
              <Link href="/docs/physics/ert_ip" className="text-blue-600 hover:underline">
                ERT/IP (Electrical Resistivity & Induced Polarization)
              </Link>
            </li>
          </ul>
        </div>

        <div className="border rounded-lg p-6">
          <h2 className="text-2xl font-semibold mb-4">Baseline Implementations</h2>
          <ul className="space-y-2">
            <li>
              <Link href="/docs/physics/seismic" className="text-blue-600 hover:underline">
                Seismic
              </Link>
            </li>
            <li>
              <Link href="/docs/physics/gpr" className="text-blue-600 hover:underline">
                GPR (Ground Penetrating Radar)
              </Link>
            </li>
            <li>
              <Link href="/docs/physics/magnetics" className="text-blue-600 hover:underline">
                Magnetics
              </Link>
            </li>
            <li>
              <Link href="/docs/physics/gravity" className="text-blue-600 hover:underline">
                Gravity
              </Link>
            </li>
            <li>
              <Link href="/docs/physics/em" className="text-blue-600 hover:underline">
                EM (Electromagnetic)
              </Link>
            </li>
          </ul>
        </div>
      </div>

      <div className="border-t pt-8">
        <h2 className="text-2xl font-semibold mb-4">Documentation</h2>
        <ul className="space-y-2">
          <li>
            <Link href="/docs/physics/README" className="text-blue-600 hover:underline">
              Physics Documentation Overview
            </Link>
          </li>
          <li>
            <Link href="/docs/reproducibility" className="text-blue-600 hover:underline">
              Reproducibility Guide
            </Link>
          </li>
          <li>
            <Link href="/docs/INDEX" className="text-blue-600 hover:underline">
              Complete Documentation Index
            </Link>
          </li>
        </ul>
      </div>

      <div className="border-t pt-8 mt-8">
        <h2 className="text-2xl font-semibold mb-4">Model Registry</h2>
        <p className="mb-4">
          All forward models and inversion solvers are registered with stable identifiers:
        </p>
        <code className="block bg-gray-100 p-4 rounded">
          Format: {"{"}method{"}"}:{"{"}model_name{"}"}:{"{"}model_version{"}"}
          <br />
          Example: ert:ert_2d_fdm:1.0.0
        </code>
        <p className="mt-4 text-sm text-gray-600">
          See the <Link href="/docs/developer/architecture" className="text-blue-600 hover:underline">Developer Guide</Link> for details.
        </p>
      </div>
    </div>
  );
}
