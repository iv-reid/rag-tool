'use client';

import { Card, CardHeader, CardTitle, CardContent, Button, Badge } from '@agency-os/design-system';
import { useState } from 'react';

export default function DashboardPage() {
  const [activeTab, setActiveTab] = useState('projects');

  const projects = [
    { id: 'proj_1', name: 'E-commerce Platform Rebuild', progress: 75, health: 'green' },
    { id: 'proj_2', name: 'Mobile App Development', progress: 40, health: 'yellow' },
  ];

  const proposals = [
    { id: 'prop_1', title: 'Cloud Migration Proposal', amount: 150000, date: '2024-11-15' },
  ];

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 py-6">
          <div className="flex items-center justify-between">
            <h1 className="text-2xl font-bold text-gray-900">Agency OS Client Portal</h1>
            <div className="flex items-center gap-4">
              <span className="text-sm text-gray-600">Welcome, Acme Corp</span>
              <Button size="sm" variant="outline">Sign Out</Button>
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-8">
        <div className="flex gap-4 mb-8 border-b border-gray-200">
          {['projects', 'proposals', 'invoices'].map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={'px-4 py-2 text-sm font-medium capitalize ' + (
                activeTab === tab ? 'text-blue-600 border-b-2 border-blue-600' : 'text-gray-600'
              )}
            >
              {tab}
            </button>
          ))}
        </div>

        {activeTab === 'projects' && (
          <div className="space-y-6">
            <h2 className="text-xl font-semibold">Active Projects</h2>
            <div className="grid gap-6 md:grid-cols-2">
              {projects.map((project) => (
                <Card key={project.id}>
                  <CardHeader>
                    <div className="flex items-start justify-between">
                      <CardTitle>{project.name}</CardTitle>
                      <Badge variant={project.health === 'green' ? 'success' : 'warning'}>
                        {project.health === 'green' ? 'On Track' : 'At Risk'}
                      </Badge>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-4">
                      <div>
                        <div className="flex justify-between text-sm mb-2">
                          <span>Progress</span>
                          <span>{project.progress}%</span>
                        </div>
                        <div className="w-full bg-gray-200 rounded-full h-2">
                          <div className="bg-blue-600 h-2 rounded-full" style={{ width: project.progress + '%' }} />
                        </div>
                      </div>
                      <Button size="sm" variant="outline" fullWidth>View Details</Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {activeTab === 'proposals' && (
          <div className="space-y-6">
            <h2 className="text-xl font-semibold">Proposals</h2>
            {proposals.map((proposal) => (
              <Card key={proposal.id}>
                <CardContent>
                  <div className="flex justify-between">
                    <div>
                      <h3 className="font-semibold">{proposal.title}</h3>
                      <p className="text-sm text-gray-600">{proposal.date}</p>
                    </div>
                    <Badge variant="success">Signed</Badge>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        {activeTab === 'invoices' && (
          <Card><CardContent><p>No invoices available</p></CardContent></Card>
        )}
      </main>
    </div>
  );
}
