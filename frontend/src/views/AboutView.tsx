import React from 'react';
import { ShieldAlert, Target, Users, Ban } from 'lucide-react';
import { DeploymentSummary } from '../types';

export const AboutView: React.FC<{ deployment: DeploymentSummary | null }> = ({ deployment }) => (
  <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
    <section className="bg-[#1D1D1D] border border-[#2E2E2E]/60 rounded-[28px] p-7">
      <div className="flex items-center gap-2.5 text-[#B9F54F] mb-3">
        <Target className="w-5 h-5" />
        <h2 className="font-display font-bold uppercase text-2xl text-white">Purpose &amp; Goal</h2>
      </div>
      <p className="text-sm text-[#8C8C8C] leading-relaxed">
        <strong className="text-white">Waste Management Analytics</strong> is a browser-based decision-support dashboard that organizes waste measurements across dates, locations, categories, units, segregation status, and pickup details. It gives each authorized user a private workspace to validate and save records alongside a deterministic, data-grounded assistant.
      </p>
      <p className="text-sm text-[#8C8C8C] leading-relaxed mt-3">
        By keeping formulas, conversion factors, thresholds, and validation issues visible before analysis, teams can compare Residential, Market, Campus, and Park sites transparently.
      </p>
    </section>

    <section className="bg-[#1D1D1D] border border-[#2E2E2E]/60 rounded-[28px] p-7">
      <div className="flex items-center gap-2.5 text-[#B9F54F] mb-3">
        <Users className="w-5 h-5" />
        <h2 className="font-display font-bold uppercase text-2xl text-white">Primary Users</h2>
      </div>
      <ul className="space-y-2 text-sm text-[#8C8C8C]">
        <li>• Municipal and campus operations teams reviewing daily waste patterns</li>
        <li>• Sustainability coordinators tracking segregation progress across sites</li>
        <li>• Waste auditors inspecting raw-vs-normalized records and data quality logs</li>
        <li>• Project evaluators testing workflows with the isolated synthetic demo sandbox</li>
      </ul>
    </section>

    <section className="bg-[#1D1D1D] border border-[#2E2E2E]/60 rounded-[28px] p-7">
      <div className="flex items-center gap-2.5 text-[#FF9B2F] mb-3">
        <Ban className="w-5 h-5" />
        <h2 className="font-display font-bold uppercase text-2xl text-white">Outside Initial Release</h2>
      </div>
      <ul className="space-y-2 text-sm text-[#8C8C8C]">
        <li>• Automated collection route optimization</li>
        <li>• Live IoT / smart-bin sensor ingestion</li>
        <li>• Verified regulatory compliance reporting</li>
        <li>• Production-grade AI forecasting</li>
      </ul>
      <p className="text-[12px] text-[#FF9B2F] mt-4">
        This dashboard is decision support only — local service standards and human review remain necessary.
      </p>
    </section>

    <section className="bg-[#1D1D1D] border border-[#FF9B2F]/40 rounded-[28px] p-7">
      <div className="flex items-center gap-2.5 text-[#FF9B2F] mb-3">
        <ShieldAlert className="w-5 h-5" />
        <h2 className="font-display font-bold uppercase text-2xl text-white">Risks &amp; Practical Limits</h2>
      </div>
      <ul className="space-y-2.5 text-sm text-[#8C8C8C] leading-relaxed">
        <li>• <strong className="text-white">Consistency:</strong> The quality of site comparisons depends on consistent source records, units, and agreed category definitions.</li>
        <li>• <strong className="text-white">Gaps &amp; forecasts:</strong> Uploaded measurements can contain gaps or errors, and forecasts can be misleading without adequate historical depth.</li>
        <li>• <strong className="text-white">Storage durability:</strong> Account sign-in alone does not make local file storage durable. {deployment?.mode === 'local' ? 'Currently running Local SQLite prototype mode.' : 'Hosted mode requires managed PostgreSQL and automated backups.'}</li>
        <li>• <strong className="text-white">Chatbot accuracy:</strong> A chatbot can misstate results unless numeric answers come from controlled server-side calculations verified against the active dataset.</li>
      </ul>
    </section>
  </div>
);
